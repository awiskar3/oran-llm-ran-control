"""Explicit secondary gain references; never redefine the success criterion."""
from . import intents


def feasible_reference(task):
    safe=[c['value'] for c in task['candidates'] if not c.get('error') and not c.get('harm')]
    if not safe:
        raise ValueError('No guard-feasible candidate for gain normalization')
    return (min if intents.FAMILIES[task['intent']['family']]['better']=='lower' else max)(safe)


def feasible_reference_gain(task,value):
    # Harm by the model's action remains a separate outcome; this changes only
    # the reference denominator and must not be called guarded success.
    return max(-1.,intents.gain(task['intent'],value,task['noop']['value'],feasible_reference(task)))
