"""Geographic scope: Lazio is school-only; Campania keeps all existing sectors."""
CAMPANIA=('Avellino','Benevento','Caserta','Napoli','Salerno')
LAZIO=('Frosinone','Latina','Rieti','Roma','Viterbo')
LAZIO_AREAS=(*LAZIO,'Lazio')
REGIONS=('CAMPANIA','LAZIO')

def in_scope(row):
    return row.get('province') not in LAZIO_AREAS or row.get('sector')=='Scuole'

def school_registry_complete(directory):
    groups=directory.get('groups',[])
    return set(directory.get('regions',[]))==set(REGIONS) and set((*CAMPANIA,*LAZIO)).issubset({g.get('province') for g in groups}) and not directory.get('error')
