"""Strict subset executor for the real economy scripts, not the HOI4 engine.

Scope frames are preserved across scripted-effect calls. Unknown commands fail.
National modifier readback includes our active modifier so drift tests can catch
self-compounding. This cannot prove that HOI4 evaluates the same scopes.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from test_colonial_scripts import parse, get, compare

ROOT = Path(__file__).resolve().parents[1]


@dataclass(eq=False)
class Scope:
    kind: str
    tag: str = ''
    values: dict = field(default_factory=dict)
    flags: set = field(default_factory=set)
    mods: set = field(default_factory=set)
    controller: object = None
    cores: set = field(default_factory=set)
    africa: bool = False
    coastal: bool = False
    exists: bool = True
    base: dict = field(default_factory=dict)
    at_war: bool = False


class World:
    def __init__(self):
        self.global_scope = Scope('global')
        self.targets = {}
        self.countries = []
        self.states = []
        self.effects = {}
        for p in (ROOT/'common/scripted_effects').glob('afc_economy*.txt'):
            self.effects.update({k:v for k,_,v in parse(p)})
        self.triggers = {k:v for k,_,v in parse(ROOT/'common/scripted_triggers/afc_economy_triggers.txt')}
        self.global_scope.values['afc_econ_us_industry_reference'] = Decimal('166.262')

    def country(self, tag):
        c = Scope('country',tag)
        self.countries.append(c)
        return c

    def state(self, country, pop=400000, c=2, m=0, core=True, productivity=1, person=68):
        s = Scope('state',controller=country,cores={country} if core else set())
        s.values.update({k:Decimal(str(v)) for k,v in {
            'state_population_k':pop/1000,'building_level@industrial_complex':c,
            'building_level@arms_factory':m, 'non_damaged_building_level@industrial_complex':c,
            'non_damaged_building_level@arms_factory':m,'compliance':0,
            'afc_econ_person_value':person,'afc_econ_productivity':productivity}.items()})
        s.flags.add('afc_econ_profile'); self.states.append(s)
        return s

    def scope(self, name, stack):
        if name == 'PREV': return stack[-2]
        if name in ('CONTROLLER','controller'): return stack[-1].controller
        if name == 'ROOT': return stack[0]
        if name == 'THIS': return stack[-1]
        if name == 'global': return self.global_scope
        raise AssertionError(f'Unknown scope: {name}')

    def value(self, text, stack):
        try: return Decimal(text)
        except Exception: pass
        if text in ('THIS','ROOT'): return self.scope(text,stack)
        if '.' in text:
            scope, key = text.split('.',1)
            return self.scope(scope,stack).values.get(key,Decimal(0))
        s=stack[-1]
        if text.startswith('modifier@'):
            key=text.split('@')[1]
            result=s.base.get(key,Decimal(0))
            if 'afc_economy_output' in s.mods:
                v={'industrial_capacity_factory':'afc_econ_military_modifier',
                   'production_speed_buildings_factor':'afc_econ_construction_modifier'}[key]
                result += s.values.get(v,Decimal(0))
            return result
        return s.values.get(text,Decimal(0))

    def conditions(self, block, stack):
        results=[];s=stack[-1]
        for k,op,v in block:
            if k=='OR': ok=any(self.conditions([e],stack) for e in v)
            elif k=='AND': ok=self.conditions(v,stack)
            elif k=='NOT': ok=not self.conditions(v,stack)
            elif k=='check_variable':
                a,cmp,b=v[0];ok=compare(self.value(a,stack),cmp,self.value(b,stack))
            elif k in ('has_state_flag','has_country_flag'): ok=v in s.flags
            elif k=='has_global_flag': ok=v in self.global_scope.flags
            elif k=='has_dynamic_modifier': ok=get(v,'modifier') in s.mods
            elif k=='tag': ok=s.tag==v
            elif k=='exists':ok=s.exists==(v=='yes')
            elif k=='has_war':ok=s.at_war==(v=='yes')
            elif k=='always':ok=v=='yes'
            elif k=='is_core_of':ok=self.scope(v,stack) in s.cores
            elif k=='is_on_continent':ok=s.africa if v=='africa' else False
            elif k=='is_coastal':ok=s.coastal==(v=='yes')
            elif k in self.triggers:ok=self.conditions(self.triggers[k],stack)==(v=='yes')
            else:raise AssertionError(f'Unknown condition {k}')
            results.append(ok)
        return all(results)

    def call(self,name,scope): self.execute(self.effects[name],[scope])

    def execute(self,block,stack):
        s=stack[-1]
        branch_taken=None
        for k,op,v in block:
            if k=='hidden_effect':
                self.execute(v,stack)
            elif k in ('set_variable','add_to_variable','subtract_from_variable','multiply_variable','divide_variable'):
                key,_,raw=v[0];dest=s
                if '.' in key:
                    prefix,key=key.split('.',1);dest=self.scope(prefix,stack)
                n=self.value(raw,stack);old=dest.values.get(key,Decimal(0))
                dest.values[key]={'set_variable':lambda:n,'add_to_variable':lambda:old+n,
                    'subtract_from_variable':lambda:old-n,'multiply_variable':lambda:old*n,
                    'divide_variable':lambda:old/n}[k]()
            elif k=='clamp_variable':
                key=get(v,'var');s.values[key]=min(self.value(get(v,'max'),stack),max(self.value(get(v,'min'),stack),self.value(key,stack)))
            elif k=='if':
                branch_taken=self.conditions(get(v,'limit'),stack)
                if branch_taken:self.execute([e for e in v if e[0]!='limit'],stack)
            elif k=='else':
                if branch_taken is None:raise AssertionError('else without if')
                if not branch_taken:self.execute(v,stack)
                branch_taken=None
            elif k in ('every_country','every_controlled_state'):
                scopes=self.countries if k=='every_country' else [t for t in self.states if t.controller is s]
                limits=[e[2] for e in v if e[0]=='limit']
                for target in scopes:
                    frames=stack+[target]
                    if not limits or self.conditions(limits[0],frames):self.execute([e for e in v if e[0]!='limit'],frames)
            elif k=='save_global_event_target_as': self.targets[v]=s
            elif k=='clear_global_event_target': self.targets.pop(v,None)
            elif k.startswith('event_target:'):
                target=self.targets.get(k.split(':',1)[1])
                if target is not None: self.execute(v,stack+[target])
            elif k in ('PREV','controller'):
                self.execute(v,stack+[self.scope(k,stack)])
            elif k in ('set_state_flag','set_country_flag'):s.flags.add(v)
            elif k in ('clr_state_flag','clr_country_flag'):s.flags.discard(v)
            elif k=='set_global_flag':self.global_scope.flags.add(v)
            elif k=='add_dynamic_modifier':s.mods.add(get(v,'modifier'))
            elif k=='force_update_dynamic_modifier':assert v=='yes'
            elif k=='add_to_array':
                key,_,raw=v[0];prefix,key=key.split('.',1)
                self.scope(prefix,stack).values.setdefault(key,[]).append(self.value(raw,stack))
            elif k in self.effects:self.execute(self.effects[k],stack)
            else:raise AssertionError(f'Unknown effect {k}')
