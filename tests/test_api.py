import os,sys
os.environ["DATABASE_URL"]="sqlite:////tmp/advocacia-test.db"
sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
from fastapi.testclient import TestClient
from app.main import app
c=TestClient(app)
def test_fluxo():
 r=c.post("/api/cadastro",json={"nome":"Dra Ana","empresa":"Ana Advocacia","email":"ana@teste.com","whatsapp":"99999999999","senha":"senha123","repita_senha":"senha123","desejo":"controlar prazos"})
 assert r.status_code==201 and r.json()["demo"] and r.json()["dias_restantes"]==14
 h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"João","documento":"123"}},headers=h).json()
 assert cli["portal_token"]
 p=c.post("/api/registros/processos",json={"data":{"numero_cnj":"00000012320268100001","cliente":"João","status":"ativo"}},headers=h)
 assert p.status_code==201 and p.json()["numero_cnj"]=="0000001-23.2026.8.10.0001"
 c.post("/api/registros/agenda",json={"data":{"titulo":"Contestação","tipo":"prazo","data":"2027-01-10"}},headers=h)
 c.post("/api/registros/financeiro",json={"data":{"descricao":"Honorários","cliente":"João","tipo":"receber","valor":1000,"status":"aberto"}},headers=h)
 d=c.get("/api/dashboard",headers=h).json();assert d["processos_ativos"]==1 and d["honorarios_receber"]==1000
 portal=c.get("/portal/"+cli["portal_token"]).json();assert portal["processos"][0]["cliente"]=="João"
 ia=c.post("/api/ia/minuta",json={"assunto":"Cobrança","fatos":"fatos","pedido":"pagar"},headers=h).json()
 assert "REVISÃO OBRIGATÓRIA" in ia["rascunho"]
 integ=c.put("/api/integracoes",json={"name":"DataJud","identifier":"x","credentials":"segredo"},headers=h).json()
 assert "aguardando validação" in integ["status"]
 lista=c.get("/api/integracoes",headers=h).text;assert "segredo" not in lista
 ideia=c.post("/api/minha-ideia",json={"texto":"quero tema verde"},headers=h).json();assert ideia["status"]=="feito"
 # isolamento: outro cliente não vê processos
 r2=c.post("/api/cadastro",json={"nome":"Dr B","empresa":"B","email":"b@teste.com","whatsapp":"98888888888","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h2={"Authorization":"Bearer "+r2.json()["token"]}
 assert c.get("/api/registros/processos",headers=h2).json()["items"]==[]
