from pymongo import MongoClient
from config import MDP_ATLAS

client = MongoClient(f"mongodb+srv://elisedroneaud_db_user:{MDP_ATLAS}@cluster0.zs7ymne.mongodb.net/")
med = client["penuries_medicaments"]["medicaments"]

# on compte les MITM du périmètre, puis ceux qui sont encore commercialisés
print("MITM :", med.count_documents({"perimetre": True, "mitm": True}))
print("MITM commercialisés :", med.count_documents({"perimetre": True, "mitm": True, "commercialise": True}))
client.close()

# MITM : 7854
# MITM commercialisés : 7812