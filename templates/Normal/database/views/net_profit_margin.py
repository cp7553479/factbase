from database.financial import margin

FACTBASE_ENTITY = {
    "id": "net_margin",
    "rdf:type": "fin:View",
    "rdfs:label": "净利率",
    "rdfs:comment": "同一期间与口径的净利润除以营业收入，以百分数表示。",
    "parameters": {"limit": 10},
}


def get(context, params):
    return margin(context["project"], **params)
