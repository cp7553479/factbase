from database.financial import read

FACTBASE_ENTITY = {
    "id": "balance",
    "rdf:type": "fin:View",
    "rdfs:label": "资产负债表",
    "rdfs:comment": "期末资产、负债和权益的时点余额。",
    "parameters": {"limit": 10},
}


def get(context, params):
    return read(context["project"], statement="balance", **params)
