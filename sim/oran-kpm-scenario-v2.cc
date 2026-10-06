// SPDX-License-Identifier: GPL-2.0-only
//
// oran-kpm-scenario.cc
//
// Derived from 5G-LENA's cttc-nr-demo.cc. Changes made for the O-RAN LLM study:
//
//  * UEs are dropped at a controllable distance from their serving gNB
//    (ueDistance + U[0, ueAreaSize], random bearing). In cttc-nr-demo every UE
//    sits inside a 3 m x 3 m square next to its gNB, so interSiteDistance
//    only changed gNB-gNB spacing, never the coverage condition.
//  * TX power and numerology are applied to *every* gNB (the demo only
//    configured gNB 0, the others silently kept the attribute defaults).
//  * The MAC scheduler is a command-line knob (RR / PF / MR / Qos, OFDMA).
//  * UE mobility uses a random heading instead of always +x.
//  * UEs attach to the gNB with the strongest RSRP (not the closest one), so
//    cellPowerOffsets move cell borders. UEs are still *dropped* around gNB
//    (i / ueNumPergNb) but may be served by a neighbour.
//  * Packet checking/printing is disabled (it only slows the simulation).
//  * Output is a single JSON file with E2SM-KPM-like per-UE measurements:
//    serving/neighbour RSRP, RSRQ, SINR, MCS, BLER, plus per-flow
//    throughput, loss, delay and jitter from FlowMonitor.
//
// Two traffic classes per cell (every other UE):
//   "urllc": small packets (packetSizeUll) on BWP 0 (band 1, numerologyBwp1)
//   "embb" : large packets (packetSizeBe)  on BWP 1 (band 2, numerologyBwp2)

#include "ns3/antenna-module.h"
#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/flow-monitor-module.h"
#include "ns3/internet-apps-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/nr-module.h"
#include "ns3/point-to-point-module.h"

#include <cmath>
#include <fstream>
#include <limits>
#include <map>
#include <sstream>
#include <vector>

using namespace ns3;

NS_LOG_COMPONENT_DEFINE("OranKpmScenario");

namespace
{

struct RadioAcc
{
    double sinrDbSum{0};
    double sinrDbMin{std::numeric_limits<double>::max()};
    double mcsSum{0};
    double tblerSum{0};
    uint64_t corrupt{0};
    uint64_t tbs{0};
    uint64_t tbBytes{0};
};

struct MeasAcc
{
    double servRsrpSum{0};
    double servRsrqSum{0};
    uint32_t servN{0};
    std::map<uint16_t, std::pair<double, uint32_t>> neighRsrp; // cellId -> (sum, n)
};

std::map<uint32_t, RadioAcc> g_radio; // key: UE node id
std::map<uint32_t, MeasAcc> g_meas;   // key: UE node id

uint32_t
NodeIdFromContext(const std::string& ctx)
{
    // "/NodeList/<id>/DeviceList/..."
    auto p = ctx.find("/NodeList/") + 10;
    return std::stoul(ctx.substr(p, ctx.find('/', p) - p));
}

void
RxPacketTraceUe(std::string ctx, RxPacketTraceParams params)
{
    auto& a = g_radio[NodeIdFromContext(ctx)];
    double sinrDb = 10 * std::log10(std::max(params.m_sinr, 1e-12));
    a.sinrDbSum += sinrDb;
    a.sinrDbMin = std::min(a.sinrDbMin, sinrDb);
    a.mcsSum += params.m_mcs;
    a.tblerSum += params.m_tbler;
    a.corrupt += params.m_corrupt ? 1 : 0;
    a.tbs++;
    a.tbBytes += params.m_tbSize;
}

void
UeMeasurements(std::string ctx,
               uint16_t /*rnti*/,
               uint16_t cellId,
               double rsrp,
               double rsrq,
               bool isServing,
               uint8_t /*ccId*/)
{
    auto& m = g_meas[NodeIdFromContext(ctx)];
    if (isServing)
    {
        m.servRsrpSum += rsrp;
        m.servRsrqSum += rsrq;
        m.servN++;
    }
    else
    {
        auto& n = m.neighRsrp[cellId];
        n.first += rsrp;
        n.second++;
    }
}

std::string
Num(double v)
{
    if (!std::isfinite(v))
    {
        return "null";
    }
    std::ostringstream o;
    o.setf(std::ios::fixed);
    o.precision(4);
    o << v;
    return o.str();
}

} // namespace

int
main(int argc, char* argv[])
{
    uint16_t gNbNum = 1;
    uint16_t ueNumPergNb = 4;
    double urllcShare = 0.5;
    double interSiteDistance = 200;
    double ueDistance = 5;
    double ueAreaSize = 20;
    double ueSpeed = 0.0;

    uint32_t packetSizeUll = 100;
    uint32_t packetSizeBe = 1252;
    uint32_t lambdaUll = 2000;
    uint32_t lambdaBe = 2000;

    Time simTime = MilliSeconds(800);
    Time udpAppStartTime = MilliSeconds(300);

    uint16_t numerologyBwp1 = 4;
    double centralFrequencyBand1 = 28e9;
    double bandwidthBand1 = 50e6;
    uint16_t numerologyBwp2 = 2;
    double centralFrequencyBand2 = 28.2e9;
    double bandwidthBand2 = 50e6;
    double totalTxPower = 35;
    std::string scheduler = "RR";
    std::string cellPowerOffsets = ""; // e.g. "0,-6,0" dB per gNB

    std::string simTag = "kpm";
    std::string outputDir = "./";

    CommandLine cmd(__FILE__);
    cmd.AddValue("gNbNum", "Number of gNBs (placed in a row)", gNbNum);
    cmd.AddValue("urllcShare", "URLLC UE share per cell (0.25, 0.5, 0.75)", urllcShare);
    cmd.AddValue("ueNumPergNb", "Number of UEs per gNB", ueNumPergNb);
    cmd.AddValue("interSiteDistance", "Distance between neighbouring gNBs [m]", interSiteDistance);
    cmd.AddValue("ueDistance", "Minimum UE-to-serving-gNB horizontal distance [m]", ueDistance);
    cmd.AddValue("ueAreaSize", "UEs are dropped in [ueDistance, ueDistance+ueAreaSize] [m]", ueAreaSize);
    cmd.AddValue("ueSpeed", "UE speed [m/s], random heading", ueSpeed);
    cmd.AddValue("packetSizeUll", "URLLC packet size [bytes]", packetSizeUll);
    cmd.AddValue("packetSizeBe", "eMBB packet size [bytes]", packetSizeBe);
    cmd.AddValue("lambdaUll", "URLLC packets/s per UE", lambdaUll);
    cmd.AddValue("lambdaBe", "eMBB packets/s per UE", lambdaBe);
    cmd.AddValue("simTime", "Simulation time", simTime);
    cmd.AddValue("appStartTime", "Traffic start time", udpAppStartTime);
    cmd.AddValue("numerologyBwp1", "Numerology of BWP 1 (URLLC)", numerologyBwp1);
    cmd.AddValue("centralFrequencyBand1", "Band 1 centre frequency [Hz]", centralFrequencyBand1);
    cmd.AddValue("bandwidthBand1", "Band 1 bandwidth [Hz] (URLLC slice)", bandwidthBand1);
    cmd.AddValue("numerologyBwp2", "Numerology of BWP 2 (eMBB)", numerologyBwp2);
    cmd.AddValue("centralFrequencyBand2", "Band 2 centre frequency [Hz]", centralFrequencyBand2);
    cmd.AddValue("bandwidthBand2", "Band 2 bandwidth [Hz] (eMBB slice)", bandwidthBand2);
    cmd.AddValue("totalTxPower", "Total gNB TX power [dBm], split by bandwidth", totalTxPower);
    cmd.AddValue("scheduler", "MAC scheduler: RR | PF | MR | Qos", scheduler);
    cmd.AddValue("cellPowerOffsets",
                 "Comma-separated per-gNB TX power offsets [dB] relative to totalTxPower",
                 cellPowerOffsets);
    cmd.AddValue("simTag", "Output file name", simTag);
    cmd.AddValue("outputDir", "Output directory", outputDir);
    cmd.Parse(argc, argv);
    NS_ABORT_MSG_IF(urllcShare <= 0 || urllcShare >= 1, "Both slices require UEs");
    NS_ABORT_MSG_IF(std::round(ueNumPergNb * urllcShare) < 1 ||
                    std::round(ueNumPergNb * urllcShare) >= ueNumPergNb,
                    "Share rounds to an empty slice");

    Config::SetDefault("ns3::NrRlcUm::MaxTxBufferSize", UintegerValue(999999999));

    // ---------------------------------------------------------------- topology
    GridScenarioHelper gridScenario;
    gridScenario.SetRows(1);
    gridScenario.SetColumns(gNbNum);
    gridScenario.SetHorizontalBsDistance(interSiteDistance);
    gridScenario.SetVerticalBsDistance(interSiteDistance);
    gridScenario.SetBsHeight(10);
    gridScenario.SetUtHeight(1.5);
    gridScenario.SetSectorization(GridScenarioHelper::SINGLE);
    gridScenario.SetBsNumber(gNbNum);
    gridScenario.SetUtNumber(ueNumPergNb * gNbNum);
    gridScenario.SetScenarioHeight(1);
    gridScenario.SetScenarioLength(1);
    gridScenario.SetUeSpeed(ueSpeed);
    gridScenario.CreateScenario();

    // Re-drop UEs around their gNB: UE i belongs to gNB (i / ueNumPergNb).
    NodeContainer gnbs = gridScenario.GetBaseStations();
    NodeContainer ues = gridScenario.GetUserTerminals();
    Ptr<UniformRandomVariable> uDist = CreateObject<UniformRandomVariable>();
    Ptr<UniformRandomVariable> uAngle = CreateObject<UniformRandomVariable>();
    Ptr<UniformRandomVariable> uHeading = CreateObject<UniformRandomVariable>();
    uDist->SetStream(1000);
    uAngle->SetStream(1001);
    uHeading->SetStream(1002);
    for (uint32_t i = 0; i < ues.GetN(); ++i)
    {
        Vector bs = gnbs.Get(i / ueNumPergNb)->GetObject<MobilityModel>()->GetPosition();
        double d = ueDistance + uDist->GetValue(0, ueAreaSize);
        double th = uAngle->GetValue(0, 2 * M_PI);
        Ptr<MobilityModel> mm = ues.Get(i)->GetObject<MobilityModel>();
        mm->SetPosition(Vector(bs.x + d * std::cos(th), bs.y + d * std::sin(th), 1.5));
        if (ueSpeed > 0)
        {
            double h = uHeading->GetValue(0, 2 * M_PI);
            mm->GetObject<ConstantVelocityMobilityModel>()->SetVelocity(
                Vector(ueSpeed * std::cos(h), ueSpeed * std::sin(h), 0));
        }
    }

    NodeContainer ueUllContainer;
    NodeContainer ueBeContainer;
    for (uint32_t j = 0; j < ues.GetN(); ++j)
    {
        ((j % ueNumPergNb) < static_cast<uint32_t>(std::round(ueNumPergNb * urllcShare)) ? ueUllContainer : ueBeContainer).Add(ues.Get(j));
    }

    // ---------------------------------------------------------------- NR stack
    Ptr<NrPointToPointEpcHelper> nrEpcHelper = CreateObject<NrPointToPointEpcHelper>();
    Ptr<IdealBeamformingHelper> idealBeamformingHelper = CreateObject<IdealBeamformingHelper>();
    Ptr<NrHelper> nrHelper = CreateObject<NrHelper>();
    nrHelper->SetBeamformingHelper(idealBeamformingHelper);
    nrHelper->SetEpcHelper(nrEpcHelper);

    std::string schedName = "ns3::NrMacSchedulerOfdma" + scheduler;
    TypeId schedTid;
    NS_ABORT_MSG_IF(!TypeId::LookupByNameFailSafe(schedName, &schedTid),
                    "Unknown scheduler " << schedName);
    nrHelper->SetSchedulerTypeId(schedTid);

    CcBwpCreator ccBwpCreator;
    CcBwpCreator::SimpleOperationBandConf bandConf1(centralFrequencyBand1, bandwidthBand1, 1);
    OperationBandInfo band1 = ccBwpCreator.CreateOperationBandContiguousCc(bandConf1);
    CcBwpCreator::SimpleOperationBandConf bandConf2(centralFrequencyBand2, bandwidthBand2, 1);
    OperationBandInfo band2 = ccBwpCreator.CreateOperationBandContiguousCc(bandConf2);

    Ptr<NrChannelHelper> channelHelper = CreateObject<NrChannelHelper>();
    channelHelper->ConfigureFactories("UMi", "Default", "ThreeGpp");
    channelHelper->SetChannelConditionModelAttribute("UpdatePeriod", TimeValue(MilliSeconds(0)));
    channelHelper->SetPathlossAttribute("ShadowingEnabled", BooleanValue(false));
    channelHelper->AssignChannelsToBands({band1, band2});
    BandwidthPartInfoPtrVector allBwps = CcBwpCreator::GetAllBwps({band1, band2});

    idealBeamformingHelper->SetAttribute("BeamformingMethod",
                                         TypeIdValue(DirectPathBeamforming::GetTypeId()));
    nrEpcHelper->SetAttribute("S1uLinkDelay", TimeValue(MilliSeconds(0)));

    nrHelper->SetUeAntennaAttribute("NumRows", UintegerValue(2));
    nrHelper->SetUeAntennaAttribute("NumColumns", UintegerValue(4));
    nrHelper->SetUeAntennaAttribute("AntennaElement",
                                    PointerValue(CreateObject<IsotropicAntennaModel>()));
    nrHelper->SetGnbAntennaAttribute("NumRows", UintegerValue(4));
    nrHelper->SetGnbAntennaAttribute("NumColumns", UintegerValue(8));
    nrHelper->SetGnbAntennaAttribute("AntennaElement",
                                     PointerValue(CreateObject<IsotropicAntennaModel>()));

    nrHelper->SetGnbBwpManagerAlgorithmAttribute("NGBR_LOW_LAT_EMBB", UintegerValue(0));
    nrHelper->SetGnbBwpManagerAlgorithmAttribute("GBR_CONV_VOICE", UintegerValue(1));

    NetDeviceContainer gnbNetDev = nrHelper->InstallGnbDevice(gnbs, allBwps);
    NetDeviceContainer ueUllNetDev = nrHelper->InstallUeDevice(ueUllContainer, allBwps);
    NetDeviceContainer ueBeNetDev = nrHelper->InstallUeDevice(ueBeContainer, allBwps);
    NetDeviceContainer ueNetDevs;
    ueNetDevs.Add(ueUllNetDev);
    ueNetDevs.Add(ueBeNetDev);
    nrHelper->AssignStreams({.scenario = &gridScenario, .gnbDevs = gnbNetDev, .ueDevs = ueNetDevs});

    std::vector<double> powerOffsets(gnbNetDev.GetN(), 0.0);
    {
        std::stringstream ss(cellPowerOffsets);
        std::string tok;
        for (uint32_t g = 0; std::getline(ss, tok, ',') && g < powerOffsets.size(); ++g)
        {
            powerOffsets[g] = std::stod(tok);
        }
    }
    double totalBandwidth = bandwidthBand1 + bandwidthBand2;
    for (uint32_t g = 0; g < gnbNetDev.GetN(); ++g)
    {
        double x = std::pow(10, (totalTxPower + powerOffsets[g]) / 10);
        NrHelper::GetGnbPhy(gnbNetDev.Get(g), 0)
            ->SetAttribute("Numerology", UintegerValue(numerologyBwp1));
        NrHelper::GetGnbPhy(gnbNetDev.Get(g), 0)
            ->SetTxPower(10 * std::log10((bandwidthBand1 / totalBandwidth) * x));
        NrHelper::GetGnbPhy(gnbNetDev.Get(g), 1)
            ->SetAttribute("Numerology", UintegerValue(numerologyBwp2));
        NrHelper::GetGnbPhy(gnbNetDev.Get(g), 1)
            ->SetTxPower(10 * std::log10((bandwidthBand2 / totalBandwidth) * x));
    }

    auto [remoteHost, remoteHostIpv4Address] =
        nrEpcHelper->SetupRemoteHost("100Gb/s", 2500, Seconds(0.000));
    InternetStackHelper internet;
    internet.Install(ues);
    Ipv4InterfaceContainer ueUllIpIface = nrEpcHelper->AssignUeIpv4Address(ueUllNetDev);
    Ipv4InterfaceContainer ueBeIpIface = nrEpcHelper->AssignUeIpv4Address(ueBeNetDev);
    // Cell selection by strongest received power: per-cell TX power (incl. offset)
    // minus the 3GPP UMi pathloss with its LOS/NLOS state, so power offsets shift
    // cell borders like they would in a real network. Beamforming gain is taken as
    // equal for all cells. NrHelper::AttachToMaxRsrpGnb is not used because it needs
    // >= 20 PRBs on the primary carrier for the SSB, which narrow/high-numerology
    // URLLC carriers do not have.
    auto attachToStrongest = [&](const NetDeviceContainer& ueDevs) {
        for (uint32_t u = 0; u < ueDevs.GetN(); ++u)
        {
            Ptr<MobilityModel> ueMm = ueDevs.Get(u)->GetNode()->GetObject<MobilityModel>();
            double best = -std::numeric_limits<double>::infinity();
            Ptr<NetDevice> bestGnb;
            for (uint32_t g = 0; g < gnbNetDev.GetN(); ++g)
            {
                Ptr<NrGnbPhy> phy = NrHelper::GetGnbPhy(gnbNetDev.Get(g), 0);
                Ptr<MobilityModel> gnbMm = gnbNetDev.Get(g)->GetNode()->GetObject<MobilityModel>();
                double rx = phy->GetSpectrumPhy()
                                ->GetSpectrumChannel()
                                ->GetPropagationLossModel()
                                ->CalcRxPower(phy->GetTxPower(), gnbMm, ueMm);
                if (rx > best)
                {
                    best = rx;
                    bestGnb = gnbNetDev.Get(g);
                }
            }
            nrHelper->AttachToGnb(ueDevs.Get(u), bestGnb);
        }
    };
    attachToStrongest(ueUllNetDev);
    attachToStrongest(ueBeNetDev);

    // ---------------------------------------------------------------- traffic
    uint16_t dlPortUll = 1234;
    uint16_t dlPortBe = 1235;
    ApplicationContainer serverApps;
    UdpServerHelper sinkUll(dlPortUll);
    UdpServerHelper sinkBe(dlPortBe);
    serverApps.Add(sinkUll.Install(ueUllContainer));
    serverApps.Add(sinkBe.Install(ueBeContainer));

    UdpClientHelper clientUll;
    clientUll.SetAttribute("MaxPackets", UintegerValue(0xFFFFFFFF));
    clientUll.SetAttribute("PacketSize", UintegerValue(packetSizeUll));
    clientUll.SetAttribute("Interval", TimeValue(Seconds(1.0 / lambdaUll)));
    NrQosFlow ullFlow(NrQosFlow::NGBR_LOW_LAT_EMBB);
    Ptr<NrQosRule> ullRule = Create<NrQosRule>();
    NrQosRule::PacketFilter pfUll;
    pfUll.localPortStart = dlPortUll;
    pfUll.localPortEnd = dlPortUll;
    ullRule->Add(pfUll);

    UdpClientHelper clientBe;
    clientBe.SetAttribute("MaxPackets", UintegerValue(0xFFFFFFFF));
    clientBe.SetAttribute("PacketSize", UintegerValue(packetSizeBe));
    clientBe.SetAttribute("Interval", TimeValue(Seconds(1.0 / lambdaBe)));
    NrQosFlow beFlow(NrQosFlow::GBR_CONV_VOICE);
    Ptr<NrQosRule> beRule = Create<NrQosRule>();
    NrQosRule::PacketFilter pfBe;
    pfBe.localPortStart = dlPortBe;
    pfBe.localPortEnd = dlPortBe;
    beRule->Add(pfBe);

    ApplicationContainer clientApps;
    for (uint32_t i = 0; i < ueUllContainer.GetN(); ++i)
    {
        clientUll.SetAttribute("Remote",
                               AddressValue(addressUtils::ConvertToSocketAddress(
                                   ueUllIpIface.GetAddress(i), dlPortUll)));
        clientApps.Add(clientUll.Install(remoteHost));
        nrHelper->ActivateDedicatedQosFlow(ueUllNetDev.Get(i), ullFlow, ullRule);
    }
    for (uint32_t i = 0; i < ueBeContainer.GetN(); ++i)
    {
        clientBe.SetAttribute("Remote",
                              AddressValue(addressUtils::ConvertToSocketAddress(
                                  ueBeIpIface.GetAddress(i), dlPortBe)));
        clientApps.Add(clientBe.Install(remoteHost));
        nrHelper->ActivateDedicatedQosFlow(ueBeNetDev.Get(i), beFlow, beRule);
    }
    serverApps.Start(udpAppStartTime);
    clientApps.Start(udpAppStartTime);
    serverApps.Stop(simTime);
    clientApps.Stop(simTime);

    // ---------------------------------------------------------------- KPM taps
    Config::Connect("/NodeList/*/DeviceList/*/ComponentCarrierMapUe/*/NrUePhy/SpectrumPhy/"
                    "RxPacketTraceUe",
                    MakeCallback(&RxPacketTraceUe));
    Config::Connect("/NodeList/*/DeviceList/*/ComponentCarrierMapUe/*/NrUePhy/"
                    "ReportUeMeasurements",
                    MakeCallback(&UeMeasurements));

    FlowMonitorHelper flowmonHelper;
    NodeContainer endpointNodes;
    endpointNodes.Add(remoteHost);
    endpointNodes.Add(ues);
    Ptr<FlowMonitor> monitor = flowmonHelper.Install(endpointNodes);

    Simulator::Stop(simTime);
    Simulator::Run();

    // ---------------------------------------------------------------- output
    monitor->CheckForLostPackets();
    Ptr<Ipv4FlowClassifier> classifier =
        DynamicCast<Ipv4FlowClassifier>(flowmonHelper.GetClassifier());
    FlowMonitor::FlowStatsContainer stats = monitor->GetFlowStats();
    std::map<Ipv4Address, FlowMonitor::FlowStats> flowByDst;
    for (auto& [id, st] : stats)
    {
        flowByDst[classifier->FindFlow(id).destinationAddress] = st;
    }
    double flowDuration = (simTime - udpAppStartTime).GetSeconds();

    std::ofstream out(outputDir + "/" + simTag + ".json", std::ofstream::trunc);
    NS_ABORT_MSG_IF(!out.is_open(), "Cannot open output file");
    out << "{\n  \"flow_duration_s\": " << Num(flowDuration) << ",\n  \"ues\": [\n";

    bool first = true;
    auto dumpUe = [&](Ptr<NetDevice> dev, Ipv4Address addr, const std::string& cls) {
        Ptr<NrUeNetDevice> ueDev = DynamicCast<NrUeNetDevice>(dev);
        Ptr<Node> node = dev->GetNode();
        uint16_t cellId = ueDev->GetCellId();
        Ptr<const NrGnbNetDevice> gnbDev = ueDev->GetTargetGnb();
        double dist = std::numeric_limits<double>::quiet_NaN();
        if (gnbDev)
        {
            dist = CalculateDistance(node->GetObject<MobilityModel>()->GetPosition(),
                                     gnbDev->GetNode()->GetObject<MobilityModel>()->GetPosition());
        }
        const RadioAcc& r = g_radio[node->GetId()];
        const MeasAcc& m = g_meas[node->GetId()];
        double bestNeigh = -std::numeric_limits<double>::infinity();
        for (auto& [cid, sn] : m.neighRsrp)
        {
            bestNeigh = std::max(bestNeigh, sn.first / sn.second);
        }
        const FlowMonitor::FlowStats* fs = flowByDst.count(addr) ? &flowByDst[addr] : nullptr;
        double nan = std::numeric_limits<double>::quiet_NaN();

        out << (first ? "" : ",\n") << "    {\"imsi\": " << ueDev->GetImsi()
            << ", \"cell_id\": " << cellId << ", \"traffic\": \"" << cls << "\""
            << ", \"distance_m\": " << Num(dist)
            << ", \"rsrp_dbm\": " << Num(m.servN ? m.servRsrpSum / m.servN : nan)
            << ", \"rsrq_db\": " << Num(m.servN ? m.servRsrqSum / m.servN : nan)
            << ", \"best_neighbor_rsrp_dbm\": " << Num(bestNeigh)
            << ", \"sinr_db\": " << Num(r.tbs ? r.sinrDbSum / r.tbs : nan)
            << ", \"sinr_min_db\": " << Num(r.tbs ? r.sinrDbMin : nan)
            << ", \"mcs\": " << Num(r.tbs ? r.mcsSum / r.tbs : nan)
            << ", \"bler\": " << Num(r.tbs ? double(r.corrupt) / r.tbs : nan)
            << ", \"tb_count\": " << r.tbs;
        if (fs)
        {
            out << ", \"offered_mbps\": " << Num(fs->txBytes * 8.0 / flowDuration / 1e6)
                << ", \"throughput_mbps\": " << Num(fs->rxBytes * 8.0 / flowDuration / 1e6)
                << ", \"tx_packets\": " << fs->txPackets << ", \"rx_packets\": " << fs->rxPackets
                << ", \"loss_pct\": "
                << Num(fs->txPackets ? 100.0 * (fs->txPackets - fs->rxPackets) / fs->txPackets
                                     : nan)
                << ", \"delay_ms\": "
                << Num(fs->rxPackets ? 1000 * fs->delaySum.GetSeconds() / fs->rxPackets : nan)
                << ", \"jitter_ms\": "
                << Num(fs->rxPackets > 1
                           ? 1000 * fs->jitterSum.GetSeconds() / (fs->rxPackets - 1)
                           : nan);
        }
        out << "}";
        first = false;
    };
    for (uint32_t i = 0; i < ueUllNetDev.GetN(); ++i)
    {
        dumpUe(ueUllNetDev.Get(i), ueUllIpIface.GetAddress(i), "urllc");
    }
    for (uint32_t i = 0; i < ueBeNetDev.GetN(); ++i)
    {
        dumpUe(ueBeNetDev.Get(i), ueBeIpIface.GetAddress(i), "embb");
    }
    out << "\n  ]\n}\n";
    out.close();

    Simulator::Destroy();
    return 0;
}
