from database.financial import read

FACTBASE_ENTITY = {
    "id": "income",
    "rdf:type": "fin:View",
    "rdfs:label": "利润表",
    "rdfs:comment": "期间收入、成本和利润。",
    "parameters": {"limit": 10},
}


def get(context, params):
    return read(context["project"], statement="income", **params)
