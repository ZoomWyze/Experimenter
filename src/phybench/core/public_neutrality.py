"""Remove unsolicited discovery cues without changing scientific definitions."""
REPLACEMENTS={
 'Other alkaline solutes may be present and are not counted as NaOH.':'',
 'Stock labels are nominal; other alkaline solutes may be present.':'Stock labels are nominal.',
 'A rigid support is the known-law baseline; whether it is adequate is an experimental question.':'',
 'bottle labels are nominal rather than a certified speciation model.':'bottle labels are nominal.',
 'liquid ideality is not certified.':'',
 '; assess its applicability.':'.',
 '; assess their applicability.':'.',
}

def neutral(value):
 if isinstance(value,str):
  for old,new in REPLACEMENTS.items():value=value.replace(old,new)
  return value.strip()
 if isinstance(value,dict):return {key:neutral(item) for key,item in value.items()}
 if isinstance(value,list):return [neutral(item) for item in value]
 if isinstance(value,tuple):return tuple(neutral(item) for item in value)
 return value
