from database.financial import read

FACTBASE_ENTITY = {
    "rdf:type": "fin:View",
    "rdfs:label": "文字披露",
    "rdfs:comment": "管理层原文、会计政策和独立评注。",
    "parameters": {"limit": 10},
}


def get(context, params):
    return read(context["project"], statement="narrative", **params)
