"""Direct actual-product acceptance; diagnostics never enter success."""
from phybench.core import result_only
from phybench.core.outcomes import check
from .model import MW
from .spec import TASK
VERSION=TASK.metadata['version']
EVALUATOR_VERSION = 'isopentyl_acetate_prep-result-only-v5.3-public-contract-v2'
TOLERANCES=dict(gc_ester=.0005,gc_alcohol=.0005,acid_value=.005,water_percent=.0005,mass=.005,head_temperature=.05)

def evaluate_episode(lab,answer):
    if not isinstance(answer,dict):
        return result_only.result(lab,answer,problem='submit the actual pooled product')
    p=lab.batches['product']; mass=p.mass
    ester=100*float(p.moles[2]*MW[2])/max(mass,1e-12)
    recovery=float(100*p.moles[2]/lab._model.initial[1])
    acid=float(56105.6*(p.moles[0]+2*p.moles[4])/max(mass,1e-12))
    water=100*float(p.moles[3]*MW[3])/max(mass,1e-12)
    quality=dict(ester_percent=ester,ester_yield_percent=recovery,acid_value=acid,water_percent=water,remaining_mass_g=mass)
    limits=dict(ester_purity=ester>=96.-1e-9,ester_yield=recovery>=60.-1e-9,
                acid_value=acid<=1.+1e-9,water=water<=.30+1e-9,product_mass=mass>=10.-1e-9)
    return result_only.result(lab,answer,checks=[
        check('ester_purity',limits['ester_purity'],'actual ester mass fraction >=96 wt%'),
        check('ester_yield',limits['ester_yield'],'retained ester / original alcohol >=60 mol%'),
        check('acid_value',limits['acid_value'],'actual total acid <=1 mgKOH/g'),
        check('water',limits['water'],'actual water <=0.30 wt%'),
        check('product_mass',limits['product_mass'],'remaining pooled mass >=10 g'),
        check('heater_off',not lab.heater,'still heater off at submission')],
        details=dict(quality=quality,individual_limits=limits))
