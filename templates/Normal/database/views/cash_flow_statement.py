from database.financial import read

FACTBASE_ENTITY = {
    "id": "cash_flow",
    "rdf:type": "fin:View",
    "rdfs:label": "现金流量表",
    "rdfs:comment": "经营、投资和筹资现金流量。",
    "parameters": {"limit": 10},
}


def get(context, params):
    return read(context["project"], statement="cash_flow", **params)
