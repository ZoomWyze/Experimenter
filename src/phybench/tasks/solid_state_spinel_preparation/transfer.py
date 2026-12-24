"""Developer construction of fitted manufacturing response expressions.

This module never enters public help and never reads a laboratory or hidden
model. Its numeric inputs must come from independent instrument calibration.
"""

def response_program(reaction_fit,barrier_fit):
    return {'constants':dict(kr=list(map(float,reaction_fit)),br=list(map(float,barrier_fit))),
            'steps':[
                {'name':'x1','expression':'1/(temperature1_c+273.15)'},
                {'name':'x2','expression':'1/(temperature2_c+273.15)'},
                {'name':'k1','expression':'exp(kr[0]*x1+kr[1])'},
                {'name':'k2','expression':'exp(kr[0]*x2+kr[1])'},
                {'name':'b1','expression':'exp(br[0]*x1+br[1])'},
                {'name':'b2','expression':'exp(br[0]*x2+br[1])'},
                {'name':'d1','expression':'k1*hours1'},
                {'name':'h1','expression':'2*d1/(1+sqrt(1+4*b1*d1))'},
                {'name':'d2','expression':'h1+b2*h1**2+k2*hours2'},
                {'name':'h2','expression':'2*d2/(1+sqrt(1+4*b2*d2))'}],
            'outputs':{'spinel_fraction':'1-exp(-h2)'}}
