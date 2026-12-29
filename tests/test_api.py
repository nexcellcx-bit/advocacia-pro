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
 portal=c.get("/portal/"+cli["portal_token"]);assert "Portal do cliente" in portal.text and "João" in portal.text
 pd=c.get("/portal/"+cli["portal_token"]+"/dados").json();assert pd["processos"][0]["cliente"]=="João"
 assert c.post("/portal/"+cli["portal_token"]+"/mensagem",json={"mensagem":"Olá escritório"}).status_code==201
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

def test_etapa3():
 r=c.post("/api/cadastro",json={"nome":"Dra C","empresa":"C Advocacia","email":"c@teste.com","whatsapp":"97777777777","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 p=c.post("/api/registros/processos",json={"data":{"numero_cnj":"00000022320268100001","cliente":"Maria","area":"Civil","status":"ativo"}},headers=h).json()
 c.post("/api/registros/movimentacoes",json={"data":{"processo_id":p["id"],"data":"2026-12-20","titulo":"Despacho"}},headers=h)
 import base64
 a=c.post("/api/anexos",json={"processo_id":p["id"],"nome":"peticao.pdf","tipo":"application/pdf","conteudo_b64":base64.b64encode(b"%PDF-teste").decode()},headers=h)
 assert a.status_code==201
 det=c.get(f"/api/processos/{p['id']}",headers=h).json()
 assert det["timeline"] and det["anexos"][0]["nome"]=="peticao.pdf" and "conteudo_b64" not in det["anexos"][0]
 assert c.get(f"/api/anexos/{a.json()['id']}/baixar",headers=h).content==b"%PDF-teste"
 at=c.post("/api/registros/atendimentos",json={"data":{"nome":"Novo Cliente","etapa":"Novo contato"}},headers=h).json()
 conv=c.post(f"/api/atendimentos/{at['id']}/converter",headers=h);assert conv.status_code==201 and conv.json()["nome"]=="Novo Cliente"
 js=c.post("/api/calculadora",json={"tipo":"juros_simples","valor":1000,"taxa":1,"meses":10},headers=h).json()
 jc=c.post("/api/calculadora",json={"tipo":"juros_compostos","valor":1000,"taxa":1,"meses":10},headers=h).json()
 assert js["resultado"]==1100 and jc["resultado"]>1100
 d=c.get("/api/dashboard3",headers=h).json();assert d["documentos"]>=0 and d["anexos"]==1 and d["versao"]=="4.20.3"
 rel=c.get("/api/relatorio/processos",headers=h).json();assert rel["total_registros"]==1
 seg=c.get("/api/seguranca",headers=h).json();assert "ADMIN_PASSWORD" in seg["orientacao"]

def test_forca_tarefa():
 import base64,hashlib,hmac,struct,time,json
 r=c.post("/api/cadastro",json={"nome":"Dra D","empresa":"D Advocacia","email":"d@teste.com","whatsapp":"96666666666","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 # calculadoras novas
 for tipo,body in [("rescisao",{"salario":3000,"dias":15,"meses":12}),("horas_extras",{"salario":2200,"percentual":50,"horas":10}),
  ("atualizacao",{"valor":1000,"indice":10}),("remicao",{"dias":9}),("beneficio",{"valor":2000,"percentual":60})]:
  x=c.post("/api/calculadora",json={"tipo":tipo,**body},headers=h);assert x.status_code==200 and x.json()["memoria"],tipo
 assert c.post("/api/calculadora",json={"tipo":"multa","valor":-1,"percentual":10},headers=h).status_code==400
 # backup export + restaurar sem duplicar
 c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Backup"}},headers=h)
 bk=c.get("/api/backup",headers=h);assert bk.status_code==200
 dados=json.loads(bk.text);assert dados["registros"]
 n1=c.post("/api/backup/restaurar",json={"registros":dados["registros"]},headers=h).json()["importados"];assert n1==0
 # auditoria
 assert c.get("/api/auditoria",headers=h).json()["items"]
 # MFA configurar/confirmar/login
 cfg=c.post("/api/mfa/configurar",headers=h).json();secret=cfg["secret"]
 key=base64.b32decode(secret+"="*(-len(secret)%8));msg=struct.pack(">Q",int(time.time())//30)
 hh=hmac.new(key,msg,hashlib.sha1).digest();o=hh[-1]&15;code=f"{(struct.unpack('>I',hh[o:o+4])[0]&0x7fffffff)%1000000:06d}"
 assert c.post("/api/mfa/confirmar",json={"code":code},headers=h).json()["mfa"]
 assert c.post("/api/login",json={"username":"d@teste.com","password":"senha123"}).status_code==401
 assert c.post("/api/login",json={"username":"d@teste.com","password":"senha123","mfa_code":code}).status_code==200
 assert c.post("/api/mfa/desativar",json={"code":code},headers=h).json()["mfa"] is False
 # headers segurança
 assert c.get("/health").headers.get("x-content-type-options")=="nosniff"

def test_40():
 r=c.post("/api/cadastro",json={"nome":"Dr E","empresa":"E Advocacia","email":"e@teste.com","whatsapp":"95555555555","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente 4","documento":"123.456.789-00","whatsapp":"(99) 99999-9999"}},headers=h).json()
 assert c.post("/api/registros/clientes",json={"data":{"nome":"Dup","documento":"12345678900"}},headers=h).status_code==409
 c.post("/api/registros/processos",json={"data":{"numero_cnj":"00000010020248140001","cliente_id":cli["id"],"cliente":"Cliente 4"}},headers=h)
 central=c.get(f"/api/clientes/{cli['id']}/central",headers=h).json();assert central["resumo"]["processos_ativos"]==1
 adv=c.post("/api/registros/advogados",json={"data":{"nome":"Dr E","oab":"12345","seccional":"MA"}},headers=h);assert adv.status_code==201
 cert=c.post("/api/registros/certificados",json={"data":{"advogado":"Dr E","tipo":"A1","validade":"2027-01-01","senha":"segredo","pfx":"x"}},headers=h).json()
 assert "senha" not in cert and "pfx" not in cert
 ex=c.post("/api/registros/execucao_penal",json={"data":{"cliente":"Cliente 4","pena_total":"5 anos","regime":"semiaberto"}},headers=h);assert ex.status_code==201
 mod=c.post("/api/modelos-biblioteca/preencher",json={"modelo":"procuracao_ad_judicia","cliente_id":cli["id"]},headers=h).json()
 assert "Cliente 4" in mod["texto"] and "Revisão" in mod["texto"]
 ag=c.post("/api/registros/agenda",json={"data":{"titulo":"Audiência","tipo":"audiência","data":"2026-12-30","cliente":"Cliente 4"}},headers=h);assert ag.status_code==201
 assert c.post("/api/usuarios",json={"nome":"X","email":"x@teste.com","senha":"senha123","papel":"Administrador"},headers=h).status_code==403
 cores=c.get("/api/relatorio-cores",headers=h).json();assert cores["verde"] and cores["vermelho"]==[]
 page=c.get("/").text;assert "mascaraTel" in page and "Adicionar cliente" in page and "Novo agendamento" in page

def test_consulta_cpf():
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Consulta","documento":"123.456.789-09","whatsapp":"(99) 98888-7777","email":"cc@teste.com"}},headers=h).json()
 c.post("/api/registros/processos",json={"data":{"numero_cnj":"00000020020248140001","cliente_id":cli["id"],"cliente":"Cliente Consulta","status":"em andamento","observacao":"mandado de prisão em aberto registrado"}},headers=h)
 c.post("/api/registros/financeiro",json={"data":{"cliente":"Cliente Consulta","tipo":"receber","valor":500,"status":"aberto"}},headers=h)
 import app.main as M
 orig=M._http_json
 def fake(url,data=None,headers=None,timeout=12):
  if "comunicaapi" in url:
   assert "nomeParte=Cliente+Consulta" in url or "nomeParte=Cliente%20Consulta" in url
   return {"count":2,"items":[{"numero_processo":"00000020020248140001","numeroprocessocommascara":"0000002-00.2024.8.14.0001","siglaTribunal":"TJPA","nomeClasse":"Ação Penal","data_disponibilizacao":"2026-12-01","tipoComunicacao":"Intimação","texto":"expedido mandado de prisão preventiva"}]}
  if "datajud" in url:
   return {"hits":{"hits":[{"_source":{"classe":{"nome":"Ação Penal"},"orgaoJulgador":{"nome":"Vara Criminal"},"grau":"G1","movimentos":[{"nome":"Juntada","dataHora":"2026-12-02T10:00:00"}]}}]}}
  raise AssertionError(url)
 M._http_json=fake
 try:d=c.post("/api/clientes/consultar-documento",json={"documento":"12345678909","nome":"Cliente Consulta"},headers=h)
 finally:M._http_json=orig
 assert d.status_code==200,d.text
 j=d.json();assert j["encontrado"] and j["preenchimento"]["whatsapp"]=="(99) 98888-7777"  # nome digitado não volta p/ sobrescrever
 assert j["resumo"]["processos_abertos"]==1 and j["resumo"]["mandados_registrados"]==1 and j["resumo"]["pendencias_financeiras"]==1
 assert j["pasta_consulta"]["id"] and "DJEN" in j["aviso"]
 assert j["externo"]["processos"][0]["tribunal"]=="TJPA" and j["externo"]["processos"][0]["movimentos"][0]["nome"]=="Juntada"
 assert j["resumo"]["mandados_publicacoes"]==1 and any("DJEN" in f["fonte"] and "✅" in f["status"] for f in j["externo"]["fontes"])
 assert c.post("/api/clientes/consultar-documento",json={"documento":"11111111111"},headers=h).status_code==400
 page=c.get("/").text;assert "Consultar CPF/CNPJ" in page and "Consulta nacional CNJ" in page
 assert "bolinha" in page and "@keyframes girar" in page and "btn.disabled=true" in page and "Consultando…" in page and "btn.disabled=false" in page
 assert "🚨 MANDADO DE PRISÃO — ATENÇÃO" in page and "background:#b00020" in page
 assert "✅ MANDADO DE PRISÃO: NENHUM ENCONTRADO" in page and "background:#e8f5e9" in page

def test_consulta_cpf_preenche_nome_djen():
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 item=lambda num:{"numero_processo":num,"numeroprocessocommascara":num,"siglaTribunal":"TJMA","nomeClasse":"Ação Penal","data_disponibilizacao":"2026-12-01","tipoComunicacao":"Intimação","texto":"intime-se","destinatarios":[{"nome":"MARIA DAS DORES SILVA","polo":"P"}],"destinatariosadvogados":[{"nome":"ADVOGADO EXEMPLO"}]}
 djen={"count":2,"items":[item("00000030020248100001"),item("00000040020248100001")]}
 d=c.post("/api/clientes/consultar-documento",json={"documento":"52998224725","nome":"","djen":djen,"datajud":{}},headers=h)
 assert d.status_code==200,d.text
 j=d.json();assert j["preenchimento"]["nome"]=="Maria das Dores Silva",j["preenchimento"]
 assert "2 processo(s)" in j["preenchimento"]["observacao"]
 assert j["pasta_consulta"]["nome_extraido_djen"]=="Maria das Dores Silva"
 assert len(j["pasta_consulta"]["detalhe_processos_externos"])==2
 # nome digitado nunca é sobrescrito
 d2=c.post("/api/clientes/consultar-documento",json={"documento":"52998224725","nome":"Nome Digitado","djen":djen,"datajud":{}},headers=h).json()
 assert "nome" not in d2["preenchimento"]
 page=c.get("/").text;assert "Cadastro preenchido parcialmente" in page and "nada do que você digitou foi apagado" in page


def test_processos_formulario():
 page=c.get("/").text
 for txt in ["＋ Adicionar processo","Pesquisar número CNJ","Importar da consulta CPF/CNPJ","Número CNJ","Parte contrária","Advogado responsável","Data de distribuição","Valor da causa","mascaraCnj"]:
  assert txt in page,txt


def test_detalhe_processo_consulta():
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 djen={"count":1,"items":[{"numero_processo":"00000050020248100001","numeroprocessocommascara":"0000005-00.2024.8.10.0001","siglaTribunal":"TJMA","nomeClasse":"Procedimento Comum","data_disponibilizacao":"2026-12-20","tipoComunicacao":"Intimação","nomeOrgao":"1ª Vara Cível","texto":"Intime-se a parte autora para manifestacao.","destinatarios":[{"nome":"MARIA DAS DORES SILVA","polo":"Ativo"},{"nome":"BANCO EXEMPLO SA","polo":"Passivo"}],"destinatarioadvogados":[{"advogado":{"nome":"Dra Ana","numero_oab":"12345","uf_oab":"MA"}}]}]}
 datajud={"00000050020248100001":{"encontrado_datajud":True,"classe_datajud":"Procedimento Comum Cível","assuntos":["Indenização"],"orgao_julgador":"1ª Vara Cível de São Luís","grau":"G1","data_ajuizamento":"2024-02-01","ultima_atualizacao":"2026-12-20","sistema":"PJe","total_movimentos":2,"movimentos":[{"nome":"Juntada de petição","data":"2026-12-20T10:00:00","complementos":["Tipo: Manifestação"]},{"nome":"Distribuído","data":"2024-02-01T09:00:00"}]}}
 j=c.post("/api/clientes/consultar-documento",json={"documento":"52998224725","nome":"Maria das Dores Silva","djen":djen,"datajud":datajud},headers=h).json()
 pr=j["externo"]["processos"][0]
 assert pr["partes"][0]=={"nome":"MARIA DAS DORES SILVA","polo":"Ativo"} and pr["partes"][1]["polo"]=="Passivo"
 assert pr["advogados"][0]["oab"]=="12345 MA"
 assert pr["detalhes_publicacoes"][0]["orgao"]=="1ª Vara Cível" and "Intime-se" in pr["detalhes_publicacoes"][0]["texto"]
 assert pr["sistema"]=="PJe" and pr["total_movimentos"]==2 and pr["movimentos"][0]["complementos"]
 det=j["pasta_consulta"]["detalhe_processos_externos"][0]
 assert det["orgao_julgador"] and det["partes"] and det["movimentos"] and det["publicacoes_detalhe"][0]["tipo"]=="Intimação"
 page=c.get("/").text
 for txt in ["Detalhar processo","alternarDetalheProc","detalheProcesso","Capa do processo (DataJud/CNJ)","Partes e advogados","Movimentações (DataJud)","Publicações oficiais (DJEN)"]:
  assert txt in page,txt

def test_push_diario_bip():
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Push","documento":"111.444.777-35","whatsapp":"(99) 99999-9999"}},headers=h).json()
 from datetime import date,timedelta
 from datetime import datetime,timezone as _tz;_hoje=(datetime.now(_tz.utc)-timedelta(hours=3)).date()  # Fortaleza
 hoje=_hoje.isoformat();amanha=(_hoje+timedelta(days=1)).isoformat()
 c.post("/api/registros/agenda",json={"data":{"titulo":"Contestação Push","tipo":"prazo","data":amanha,"cliente":"Cliente Push","status":"pendente"}},headers=h)
 c.post("/api/registros/agenda",json={"data":{"titulo":"Audiência Push","tipo":"audiência","data":amanha,"hora":"09:00","cliente":"Cliente Push","status":"pendente"}},headers=h)
 c.post("/api/registros/movimentacoes",json={"data":{"processo":"0000001-23.2026.8.10.0001","data":hoje,"titulo":"Despacho novo","cliente":"Cliente Push"}},headers=h)
 chave=c.get("/api/push/chave-publica",headers=h);assert chave.status_code==200 and len(chave.json()["public_key"])>80
 # aparelho local cadastrado no banco, ligado ao cliente
 a=c.post("/api/push/assinar",json={"subscription":{"endpoint":"local://aparelho-teste","keys":{}},"cliente_id":cli["id"],"horario":"08:00","bip":True},headers=h)
 assert a.status_code==201 and a.json()["cliente"]=="Cliente Push" and a.json()["tipo"]=="local",a.text
 lista=c.get("/api/push/assinaturas",headers=h).json();assert lista["items"][0]["cliente"]=="Cliente Push" and lista["items"][0]["bip"]
 # resumo diário do cliente com prazo, audiência e movimentação
 d=c.get(f"/api/push/diario?cliente_id={cli['id']}",headers=h).json()
 assert d["prazos_24h"]==1 and d["audiencias_semana"]==1 and d["movimentacoes_recentes"]==1,d
 assert "Contestação Push" in d["corpo"] and "Audiência Push" in d["corpo"]
 # teste e envio diário honestos: local não finge push externo
 t=c.post("/api/push/teste",json={"cliente_id":cli["id"]},headers=h).json()
 assert t["enviados"]==0 and "local" in t["detalhes"][0]["detalhe"]
 e=c.post("/api/push/diario/enviar",json={"cliente_id":cli["id"]},headers=h).json()
 assert e["resumo"]["total"]>=3 and "ao abrir o sistema" in e["aviso"]
 # isolamento: outro escritório não vê assinaturas
 r2=c.post("/api/login",json={"username":"b@teste.com","password":"senha123"})
 h2={"Authorization":"Bearer "+r2.json()["token"]}
 assert c.get("/api/push/assinaturas",headers=h2).json()["items"]==[]
 # service worker, manifest e tela
 assert "showNotification" in c.get("/sw.js").text and "vibrate" in c.get("/sw.js").text
 assert "ADVOCACIA PRO" in c.get("/manifest.webmanifest").text
 page=c.get("/").text
 for txt in ["Ativar notificações neste aparelho","Testar bip e notificação","Push deste cliente","bipAlerta","resumo diário","manifest.webmanifest"]:
  assert txt in page,txt

def test_defesa_criminal_contrato_procuracao():
 from app import main as _m;_m.attempts.clear()  # limite anti-abuso de cadastro/login entre testes
 r=c.post("/api/cadastro",json={"nome":"Dr Penal","empresa":"Penal Advocacia","email":"penal@teste.com","whatsapp":"93333333333","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Criminal","documento":"111.444.777-35","endereco":"Rua A, 10, Caxias/MA","whatsapp":"(99) 99999-9999"}},headers=h).json()
 adv=c.post("/api/registros/advogados",json={"data":{"nome":"Dr Penal","oab":"12345","seccional":"MA","escritorio":"Rua B, 20, Caxias/MA"}},headers=h).json()
 d=c.post("/api/defesa-criminal/contratar",json={"cliente_id":cli["id"],"advogado_id":adv["id"],
  "processo":"0000001-23.2026.8.10.0001","tribunal":"TJMA","comarca":"Caxias/MA","vara":"1ª Vara Criminal",
  "classe":"Ação Penal - Procedimento Ordinário","crime":"Art. 157 do Código Penal","fase":"Resposta à acusação",
  "situacao":"Preso(a) preventivamente","atuacao":"Pedido de liberdade; Habeas corpus; Acompanhar interrogatório",
  "honorarios":"10.000,00","entrada":"3.000,00","parcelas":"7","vencimento":"todo dia 10","forma_pagamento":"Pix",
  "cidade":"Caxias/MA"},headers=h)
 assert d.status_code==201,d.text
 j=d.json()
 assert "CONTRATO DE HONORÁRIOS" in j["contrato"] and "Cliente Criminal" in j["contrato"]
 assert "R$ 10.000,00" in j["contrato"] and "Art. 157" in j["contrato"] and "Habeas corpus" in j["contrato"]
 assert "PROCURAÇÃO AD JUDICIA" in j["procuracao"] and "OAB/MA" in j["procuracao"] and "12345" in j["procuracao"]
 assert "audiência de custódia e interrogatório" in j["procuracao"]
 # salvo no banco: execução, contrato e procuração ligados ao cliente
 ex=c.get("/api/registros/execucao_penal",headers=h).json()["items"]
 assert ex and ex[0]["cliente"]=="Cliente Criminal" and ex[0]["crime"].startswith("Art. 157")
 con=c.get("/api/registros/contratos",headers=h).json()["items"]
 assert con and "CONTRATO DE HONORÁRIOS" in con[0]["conteudo"]
 doc=c.get("/api/registros/documentos",headers=h).json()["items"]
 assert doc and doc[0]["tipo"]=="procuração" and "PROCURAÇÃO" in doc[0]["conteudo"]
 # cliente inexistente e isolamento
 assert c.post("/api/defesa-criminal/contratar",json={"cliente_id":999999},headers=h).status_code==404
 r2=c.post("/api/cadastro",json={"nome":"Dr Outro","empresa":"Outro","email":"outro-penal@teste.com","whatsapp":"94444444444","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h2={"Authorization":"Bearer "+r2.json()["token"]}
 assert c.get("/api/registros/execucao_penal",headers=h2).json()["items"]==[]
 page=c.get("/").text
 for txt in ["Contratar defesa criminal","Pesquisar cliente","buscaClienteDefesa","Ação penal","Atuação do advogado",
             "Imprimir contrato de honorários","Imprimir procuração","contratarDefesa","imprimirDocumentoDefesa"]:
  assert txt in page,txt


def test_assinatura_ideia_cert_link_qr():
 from app import main as _m;_m.attempts.clear()
 r=c.post("/api/cadastro",json={"nome":"Dra Cert","empresa":"Cert Advocacia","email":"cert@teste.com","whatsapp":"92222222222","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Assina","documento":"111.444.777-35","nascimento":"1990-05-10","endereco":"Rua A, 10"}},headers=h).json()
 adv=c.post("/api/registros/advogados",json={"data":{"nome":"Dra Cert","oab":"54321","seccional":"MA"}},headers=h).json()
 d=c.post("/api/defesa-criminal/contratar",json={"cliente_id":cli["id"],"advogado_id":adv["id"],"processo":"0000001-23.2026.8.10.0001","honorarios":"5.000,00","cidade":"Caxias/MA"},headers=h).json()
 e=c.post("/api/assinatura-ideia-cert/criar",json={"cliente_id":cli["id"],"contrato_id":d["contrato_id"],"procuracao_id":d["procuracao_id"]},headers=h)
 assert e.status_code==201,e.text
 j=e.json();assert "/assinar/" in j["link"] and "<svg" in j["qr_svg"] and len(j["hash_contrato"])==64
 assert "NÃO é certificado ICP-Brasil" in j["certificado"]["tipo"]
 token=j["link"].rsplit("/",1)[1]
 page=c.get("/assinar/"+token);assert page.status_code==200
 for txt in ["assinatura pelo celular","IDEIA CERT","digital ou o rosto","Ler o contrato","Ler a procuração","111.444.777-35"[:0]+"Cliente Assina"]:
  assert txt in page.text,txt
 assert "***.444.***-35" in page.text  # documento mascarado no cabeçalho
 # CPF errado e sem aceite recusam
 base={"nome":"Cliente Assina","documento":"111.444.777-35","nascimento":"1990-05-10","telefone":"(99) 98888-7777","email":"cli@teste.com","leu_contrato":True,"leu_procuracao":True,"aceite":True,"sem_biometria":True}
 assert c.post("/assinar/"+token+"/assinar",json={**base,"documento":"529.982.247-25"}).status_code==400
 assert c.post("/assinar/"+token+"/assinar",json={**base,"aceite":False}).status_code==400
 assert c.post("/assinar/"+token+"/assinar",json={**base,"sem_biometria":False}).status_code==428
 ok=c.post("/assinar/"+token+"/assinar",json=base);assert ok.status_code==200,ok.text
 assert ok.json()["status"]=="assinado" and len(ok.json()["selo_ideia_cert"])==64
 assert c.post("/assinar/"+token+"/assinar",json=base).status_code==409  # não assina duas vezes
 st=c.get("/api/assinatura-ideia-cert/status",headers=h).json()
 assert st["envelopes"][0]["status"]=="assinado" and "token_hash" not in st["envelopes"][0]
 con=c.get("/api/registros/contratos",headers=h).json()["items"]
 assert "assinado pelo cliente (IDEIA CERT)" in con[0]["status"]
 # cadastro completado com telefone/e-mail confirmados
 clis=c.get("/api/registros/clientes",headers=h).json()["items"]
 assert clis[0]["whatsapp"]=="99988887777" and clis[0]["email"]=="cli@teste.com"
 # isolamento
 r2=c.post("/api/cadastro",json={"nome":"Dr X","empresa":"X","email":"x-cert@teste.com","whatsapp":"91111111111","senha":"senha123","repita_senha":"senha123","desejo":"x"})
 h2={"Authorization":"Bearer "+r2.json()["token"]}
 assert c.get("/api/assinatura-ideia-cert/status",headers=h2).json()["envelopes"]==[]
 page2=c.get("/").text
 for txt in ["Gerar link/QR p/ cliente assinar (IDEIA CERT)","gerarLinkAssinatura","verStatusAssinatura"]:
  assert txt in page2,txt

def test_consulta_processual_estado_varredura():
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 item=lambda num,trib,classe,orgao,texto="intime-se": {"numero_processo":num,"numeroprocessocommascara":num,"siglaTribunal":trib,"nomeClasse":classe,"nomeOrgao":orgao,"data_disponibilizacao":"2026-12-20","tipoComunicacao":"Intimação","texto":texto,"destinatarios":[{"nome":"MARIA DAS DORES SILVA","polo":"P"}]}
 djen={"count":3,"items":[
  item("00000060020248100001","TJMA","Ação Penal - Procedimento Ordinário","1ª Vara Criminal de São Luís","expedido mandado de prisão preventiva"),
  item("00000070020248100002","TJMA","Procedimento Comum Cível","2ª Vara Cível de São Luís"),
  item("00000080020248260001","TJSP","Procedimento Comum Cível","3ª Vara Cível de São Paulo")]}
 # aba nova: nome + CPF + estado selecionado (MA), varredura nacional inclusa
 j=c.post("/api/consulta-processual",json={"documento":"52998224725","nome":"Maria das Dores Silva","estado":"MA","djen":djen,"datajud":{}},headers=h)
 assert j.status_code==200,j.text
 d=j.json();x=d["externo"];v=x["varredura"]
 assert x["estado_selecionado"]=="MA" and v["processos_no_estado"]==2 and v["processos_nacional"]==3
 assert v["civel"]==2 and v["criminal"]==1 and v["por_uf"]["MA"]==2 and v["por_uf"]["SP"]==1
 # estado selecionado vem primeiro, com UF e área da vara classificados
 assert x["processos"][0]["uf"]=="MA" and x["processos"][0]["no_estado_selecionado"]
 areas={pr["numero_cnj"]:pr["area_vara"] for pr in x["processos"]}
 assert areas["00000060020248100001"]=="Criminal" and areas["00000070020248100002"]=="Cível"
 assert d["resumo"]["mandados_publicacoes"]==1  # alerta de mandado
 assert d["pasta_consulta"]["estado_selecionado"]=="MA" and d["pasta_consulta"]["varredura"]["processos_no_estado"]==2
 # só pelo nome, sem CPF, também consulta; sem nome e sem CPF recusa
 assert c.post("/api/consulta-processual",json={"nome":"Maria das Dores Silva","estado":"","djen":djen,"datajud":{}},headers=h).status_code==200
 assert c.post("/api/consulta-processual",json={"nome":"","documento":""},headers=h).status_code==400
 page=c.get("/").text
 for txt in ["CONSULTA PROCESSUAL","consulta_processual","Estado da consulta","consultarProcessual","Gerar PDF","Enviar pelo WhatsApp","🖨️ Imprimir","imprimirConsultaProcessual","whatsappConsultaProcessual","Varredura","todas as varas (cíveis, criminais"]:
  assert txt in page,txt

def test_agenda_moderna_vespera_push():
 from datetime import datetime,timedelta
 from zoneinfo import ZoneInfo
 amanha=(datetime.now(ZoneInfo("America/Fortaleza")).date()+timedelta(days=1)).isoformat()
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Carlos Cliente","whatsapp":"(99) 98888-7777","email":"carlos@teste.com","endereco":"Rua A, Caxias/MA"}},headers=h).json()
 pr=c.post("/api/registros/processos",json={"data":{"numero_cnj":"00000092320268100001","cliente":"Carlos Cliente","cliente_id":cli["id"],"status":"ativo"}},headers=h).json()
 # sem cliente selecionado recusa; cliente inexistente 404
 assert c.post("/api/agenda",json={"data":{"tipo":"audiência"}},headers=h).status_code==400
 assert c.post("/api/agenda",json={"data":{"cliente_id":999999,"tipo":"audiência"}},headers=h).status_code==404
 ag=c.post("/api/agenda",json={"data":{"cliente_id":cli["id"],"processo_id":pr["id"],"tipo":"audiência","titulo":"Audiência de instrução",
  "data_notificacao_oficial":"2026-12-20","data_prazo_defesa":amanha,"data_audiencia":amanha,"hora_audiencia":"09:30",
  "local":"Fórum de Caxias/MA — 1ª Vara Criminal","responsavel":"Dra Ag","prioridade":"alta","status":"agendado","aviso_vespera":"sim"}},headers=h)
 assert ag.status_code==201,ag.text
 d=ag.json();assert d["cliente"]=="Carlos Cliente" and d["cliente_whatsapp"]=="(99) 98888-7777" and d["processo"]=="0000009-23.2026.8.10.0001"
 assert d["data"]==amanha and d["hora"]=="09:30"
 # aviso de véspera: audiência amanhã + prazo defesa, clicável e link WhatsApp ao cliente
 av=c.get("/api/agenda/avisos",headers=h).json();assert av["total"]>=1
 x=[i for i in av["items"] if i["id"]==d["id"]][0];assert "audiência amanhã" in x["motivos"] and "prazo de defesa amanhã" in x["motivos"]
 assert x["abrir"]==f"/?agenda={d['id']}" and x["link_whatsapp"].startswith("https://wa.me/5599988887777?text=")
 assert "audiência" in x["texto_cliente"] and "0000009-23.2026.8.10.0001" in x["texto_cliente"]
 # resumo diário destaca audiência amanhã e prazo de defesa
 res=c.get("/api/push/diario",headers=h).json();assert res["audiencias_amanha"]>=1 and res["prazos_defesa"]==1 and "AUDIÊNCIA AMANHÃ" in res["corpo"]
 # enviar véspera: aparelho local cadastrado, sem fingir push, e não duplica no mesmo dia
 c.post("/api/push/assinar",json={"subscription":{"endpoint":"local://ag-teste","keys":{}},"cliente_id":cli["id"],"horario":"08:00","bip":True},headers=h)
 e1=c.post("/api/agenda/avisos/enviar",headers=h).json();assert e1["avisos"]["total"]>=1
 e2=c.post("/api/agenda/avisos/enviar",headers=h).json();assert e2["detalhes"]==[]  # já avisado hoje
 # isolamento
 r2=c.post("/api/login",json={"username":"b@teste.com","password":"senha123"})
 h2={"Authorization":"Bearer "+r2.json()["token"]}
 assert c.get("/api/agenda/avisos",headers=h2).json()["total"]==0
 page=c.get("/").text
 for txt in ["Novo agendamento — audiência e prazo de defesa","buscaClienteAgenda","filtrarClientesAgenda","selecionarClienteAgenda",
  "Data em que o cliente foi notificado pelo oficial de justiça","Data do prazo para a defesa","Data da audiência",
  "Avisar um dia antes da audiência","criarAgenda","abrirAgendaItem","Enviar link ao cliente (WhatsApp)","v4.20.3"]:
  assert txt in page,txt


def test_agenda_videoconferencia_link_whatsapp():
 import urllib.parse
 from datetime import datetime,timedelta
 from zoneinfo import ZoneInfo
 r=c.post("/api/login",json={"username":"admin","password":"admin123"});h={"Authorization":"Bearer "+r.json()["token"]}
 adv=c.post("/api/registros/advogados",json={"data":{"nome":"Dra Vídeo","oab":"12345","seccional":"MA"}},headers=h).json()
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Vídeo","whatsapp":"(99) 97777-6666"}},headers=h).json()
 amanha=(datetime.now(ZoneInfo("America/Fortaleza")).date()+timedelta(days=1)).isoformat()
 bad=c.post("/api/agenda",json={"data":{"cliente_id":cli["id"],"tipo":"audiência","data_audiencia":amanha,"forma_audiencia":"videoconferencia","link_videoconferencia":"link-sem-https"}},headers=h)
 assert bad.status_code==400
 ag=c.post("/api/agenda",json={"data":{"cliente_id":cli["id"],"tipo":"audiência","titulo":"Audiência online","data_audiencia":amanha,"hora_audiencia":"10:00","forma_audiencia":"videoconferencia","link_videoconferencia":"https://meet.exemplo.com/audiencia-123","situacao_reu":"preso","advogado_id":adv["id"]}},headers=h)
 assert ag.status_code==201,ag.text;d=ag.json();assert d["responsavel"]=="Dra Vídeo" and d["advogado_oab"]=="12345" and d["advogado_seccional"]=="MA"
 assert d["forma_audiencia"]=="videoconferencia" and "meet.exemplo.com" in d["link_videoconferencia"]
 av=[x for x in c.get("/api/agenda/avisos",headers=h).json()["items"] if x["id"]==d["id"]][0]
 assert d["situacao_reu"]=="preso" and av["situacao_reu"]=="preso"
 assert av["forma_audiencia"]=="videoconferencia" and "https://meet.exemplo.com/audiencia-123" in av["texto_cliente"]
 assert "meet.exemplo.com" in urllib.parse.unquote(av["link_whatsapp"])
 page=c.get("/").text
 for txt in ["Forma da audiência","Fórum (presencial)","Videoconferência (online)","Link da videoconferência","Cole aqui o link passado pelo advogado","Enviar link ao cliente (WhatsApp)","alternarFormaAudiencia","enviarLinkVideoWhatsApp","Advogado / responsável","Selecione o advogado cadastrado","selecionarAdvogadoAgenda","f_advogado_oab","f_advogado_seccional","Situação do réu","Réu preso","Réu em liberdade","RÉU PRESO","destacarSituacaoReu","alertaAgendaTopo","alertaPiscar","Continuar atendimento","fecharAlertaAgendaTopo","continuarAtendimentoAlerta","verificarAlertasAgendaTopo"]:assert txt in page,txt

def test_publicacoes_quadro_importar_djen_push():
 r=c.post("/api/login",json={"username":"admin","password":"admin123"});h={"Authorization":"Bearer "+r.json()["token"]}
 adv=c.post("/api/registros/advogados",json={"data":{"nome":"Dra Pub","oab":"54321","seccional":"MA","email":"dra@escritorio.com"}},headers=h).json()
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Pub","whatsapp":"(99) 96666-5555"}},headers=h).json()
 c.post("/api/push/assinar",json={"subscription":{"endpoint":"local://pub-teste","keys":{}},"cliente_id":cli["id"],"horario":"08:00","bip":True},headers=h)
 item={"numero_processo":"00000102320268100001","siglaTribunal":"TJMA","nomeClasse":"Ação Penal","nomeOrgao":"1ª Vara Criminal","data_disponibilizacao":"2026-12-26","tipoComunicacao":"Intimação","texto":"Intime-se a defesa para apresentar alegações finais.","destinatarios":[{"nome":"Cliente Pub","polo":"P"}]}
 d=c.post("/api/publicacoes/importar-djen",json={"djen":{"items":[item]},"cliente_id":cli["id"],"advogado_id":adv["id"]},headers=h)
 assert d.status_code==200,d.text;j=d.json();assert j["novas"]==1 and j["items"][0]["status"]=="nova" and j["items"][0]["advogado_oab"]=="54321"
 d2=c.post("/api/publicacoes/importar-djen",json={"djen":{"items":[item]},"cliente_id":cli["id"],"advogado_id":adv["id"]},headers=h).json()
 assert d2["novas"]==0  # dedupe
 q=c.get("/api/publicacoes/quadro",headers=h).json();assert q["novas"]>=1 and q["config"]["aparelhos_push"]>=1
 assert any(a["oab"]=="54321" for a in q["advogados"])
 pid=j["items"][0]["id"]
 st=c.post(f"/api/publicacoes/{pid}/status",json={"status":"em análise"},headers=h);assert st.json()["status"]=="em análise"
 c.put("/api/integracoes",json={"name":"DJEN","identifier":"dra@escritorio.com","credentials":"token-teste"},headers=h)
 q2=c.get("/api/publicacoes/quadro",headers=h).json();assert q2["config"]["email_advogado"]=="dra@escritorio.com" and q2["config"]["token_salvo"]
 page=c.get("/").text
 for txt in ["Publicações e intimações — quadro","Importar publicações do DJEN","E-mail e token da API do advogado","importarPublicacoesDjen","salvarConfigPublicacoes","statusPublicacao","push automático"]:assert txt in page,txt

def test_financeiro_acordo_honorarios_assinatura():
 r=c.post("/api/login",json={"username":"admin","password":"admin123"});h={"Authorization":"Bearer "+r.json()["token"]}
 adv=c.post("/api/registros/advogados",json={"data":{"nome":"Dr Honorários","oab":"77777","seccional":"MA"}},headers=h).json()
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Honorários","whatsapp":"(99) 95555-4444"}},headers=h).json()
 bad=c.post("/api/financeiro/honorarios/acordo",json={"cliente_id":cli["id"],"valor":""},headers=h);assert bad.status_code==400
 bad2=c.post("/api/financeiro/honorarios/acordo",json={"cliente_id":999999,"valor":"10.000,00"},headers=h);assert bad2.status_code==404
 d=c.post("/api/financeiro/honorarios/acordo",json={"cliente_id":cli["id"],"advogado_id":adv["id"],"tipo_acao":"Criminal",
  "processo":"0000011-23.2026.8.10.0001","valor":"10.000,00","abrangencia":"1ª e 2ª instância",
  "forma_pagamento":"Parte do valor (entrada) + parcelas","entrada":"3.000,00","parcelas":"7","vencimento":"todo dia 10",
  "cidade":"Caxias/MA","assinatura":"digital"},headers=h)
 assert d.status_code==201,d.text;j=d.json();assert j["valor"]==10000
 assert "R$ 10.000,00" in j["documento"] and "1ª e 2ª instância" in j["documento"] and "entrada de R$ 3.000,00" in j["documento"]
 assert "TERMO DE COMPROMISSO" in j["compromisso"] and "OAB/MA" in j["documento"]
 fins=c.get("/api/registros/financeiro",headers=h).json()["items"]
 fin=[x for x in fins if x["id"]==j["financeiro_id"]][0]
 assert fin["tipo_acao"]=="Criminal" and fin["abrangencia"]=="1ª e 2ª instância" and fin["valor"]==10000
 # assinatura digital link/QR sobre acordo + compromisso
 env=c.post("/api/assinatura-ideia-cert/criar",json={"cliente_id":cli["id"],"contrato_id":j["contrato_id"],"procuracao_id":j["compromisso_id"]},headers=h)
 assert env.status_code==201,env.text;e=env.json();assert "/assinar/" in e["link"] and e["qr_svg"]
 token=e["link"].rsplit("/",1)[1]
 page_ass=c.get("/assinar/"+token).text;assert "Acordo de honorários" in page_ass
 ok=c.post("/assinar/"+token+"/assinar",json={"nome":"Cliente Honorários","documento":"52998224725","telefone":"(99) 95555-4444",
  "leu_contrato":True,"leu_procuracao":True,"aceite":True,"sem_biometria":True})
 assert ok.status_code==200,ok.text;assert ok.json()["status"]=="assinado"
 page=c.get("/").text
 for txt in ["Financeiro — Acordo de honorários","Pesquisar por CPF/CNPJ ou nome","filtrarClientesHonorarios",
  "Tipo de ação","Tributária","Família","Somente 1ª instância","Até o final do processo",
  "Integral (à vista)","Parte do valor (entrada) + parcelas","Cartão de crédito","Outra forma de pagamento",
  "gerarAcordoHonorarios","imprimirAcordoHonorarios","assinatura manual","v4.20.3"]:assert txt in page,txt

def test_whatsapp_kill_switch_desligado_fila_e_link_manual():
 # kill-switch padrão DESLIGADO: sem QR/automação/envio automático;
 # fila/histórico guardados e link manual wa.me mantido.
 import os as _os
 _os.environ.pop("WHATSAPP_AUTOMATIC_ENABLED",None)
 _os.environ["WHATSAPP_CONNECTOR_URL"]="https://conector-teste.invalid"
 _os.environ["WHATSAPP_CONNECTOR_KEY"]="chave-teste"
 try:
  r=c.post("/api/login",json={"username":"admin","password":"admin123"});h={"Authorization":"Bearer "+r.json()["token"]}
  cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Whats","whatsapp":"(99) 94444-3333"}},headers=h).json()
  st=c.get("/api/whatsapp/status",headers=h).json()
  assert st["automatico_habilitado"] is False and st["connector_installed"] is False
  assert not st["connected"] and not st["qr"]
  assert "desconectado por segurança" in st["status_label"]
  assert all(v is False for v in st["automacoes"].values())
  assert c.post("/api/whatsapp/conectar",json={},headers=h).status_code==503
  assert c.post("/api/whatsapp/desconectar",json={},headers=h).status_code==503
  # automação não dispara
  bloqueada=c.post("/api/whatsapp/enviar",json={"cliente_id":cli["id"],"mensagem":"oi","tipo":"audiencia_vespera"},headers=h)
  assert bloqueada.status_code==400
  # manual: guarda na fila + link wa.me, sem enviar
  d=c.post("/api/whatsapp/enviar",json={"cliente_id":cli["id"],"mensagem":"Lembrete da audiência amanhã.","tipo":"manual"},headers=h)
  assert d.status_code==201,d.text;j=d.json()
  assert j["status"]=="aguardando conector" and "wa.me/5599944443333" in j["link_whatsapp_web"]
  assert "desconectado por segurança" in j["erro"]
  f=c.post("/api/whatsapp/processar-fila",json={},headers=h).json()
  assert f["enviadas"]==0 and "fila" in f
  a=c.put("/api/whatsapp/automacoes",json={"automacoes":{"audiencia_vespera":True}},headers=h).json()
  assert all(v is False for v in a["automacoes"].values())
  page=c.get("/").text
  for txt in ["WhatsApp — desconectado por segurança","Fila e histórico",
   "Enviar pelo WhatsApp Web","link manual (wa.me)","v4.20.3"]:assert txt in page,txt
  assert "Gerar QR Code / conectar" not in page
 finally:
  _os.environ.pop("WHATSAPP_CONNECTOR_URL",None);_os.environ.pop("WHATSAPP_CONNECTOR_KEY",None)

def test_advogado_cadastro_rico_gravar():
 import random
 r=c.post("/api/login",json={"username":"admin","password":"admin123"});h={"Authorization":"Bearer "+r.json()["token"]}
 oab=str(random.randint(100000,999999))
 d=c.post("/api/advogados/incluir",json={"nome":"Dra Cadastro Rico","whatsapp":"99988887777","oab":oab,"seccional":"ma",
  "email":"rica@escritorio.com","endereco":"Rua A, 10","cidade":"Caxias","uf":"MA",
  "tribunais":"DataJud/CNJ, DJEN/CNJ, TJMA","certificado_tipo":"A1 (arquivo PFX/P12)",
  "certificado_arquivo":"certificado.pfx","certificado_validade":"2027-12-31","token_api":"token-secreto-teste",
  "pje_tribunal":"TJMA","pje_login":"dra.rica","pje_grau":"1º e 2º graus",
  "pje_url":"https://pje.tjma.jus.br","pje_certificado_tipo":"A3",
  "pje_certificado_validade":"2099-12-31","pje_status_cadastro":"credenciado — conferido pelo advogado"},headers=h)
 assert d.status_code==201,d.text;j=d.json()
 assert j["whatsapp"]=="(99) 98888-7777" and j["seccional"]=="MA" and j["token_salvo"]
 assert j["pje_tribunal"]=="TJMA" and j["pje_login"]=="dra.rica" and j["pje_certificado_tipo"]=="A3"
 assert j["pje_status"]=="credenciado — conferido pelo advogado" and "PJe" in j["tribunais"]
 assert "pje_senha" not in j and "pje_pfx" not in j
 com_senha=c.post("/api/advogados/incluir",json={"nome":"Dr PJe Senha","pje_tribunal":"TJMA","pje_login":"dr","pje_senha":"nao-guardar"},headers=h)
 assert com_senha.status_code==400 and "Não cadastre senha" in com_senha.text
 url_falsa=c.post("/api/advogados/incluir",json={"nome":"Dr PJe Url","pje_tribunal":"TJMA","pje_login":"dr","pje_url":"https://exemplo.com/pje"},headers=h)
 assert url_falsa.status_code==400
 assert "token_enc" not in j and "token-secreto-teste" not in str(j)
 dup=c.post("/api/advogados/incluir",json={"nome":"Outra Advogada","oab":oab,"seccional":"MA"},headers=h)
 assert dup.status_code==409
 lista=c.get("/api/registros/advogados",headers=h).json()["items"]
 assert all("token_enc" not in x for x in lista)
 certs=c.get("/api/registros/certificados",headers=h).json()["items"]
 assert any(x.get("arquivo")=="certificado.pfx" for x in certs)
 page=c.get("/").text
 for txt in ["Advogados / OAB — cadastro completo","Gravar cadastro","gravarCadastroAdvogado",
  "WhatsApp (99) 99999-9999","Tribunais / CNJ que utiliza","PJe — cadastro do advogado","Tribunal do PJe","Login do PJe (sem a senha)","Certificado do PJe","Validade do certificado do PJe","Status do cadastro no PJe","Não digite a senha","Links principais dos tribunais","https://pje.tjma.jus.br/pje/login.seam","https://pje2.tjma.jus.br/pje2g/login.seam","https://pje1g.trf1.jus.br/pje/login.seam","https://trt16.jus.br/pje","https://pjeoffice.trf3.jus.br/pjeoffice-pro/docs/userguide.html#downloads","token/cartão A3 conectado","login <b>não é automático</b>","Abrir PJe do tribunal","botaoAbrirPJe","advogadoPJeCadastrado","PJe cadastrado de","usa o PJe cadastrado do advogado","Anexar certificado","Token da API","v4.20.3"]:assert txt in page,txt

def test_peca_anexo_editor_ia_rafael():
 import base64,io,zipfile
 r=c.post("/api/login",json={"username":"admin","password":"admin123"});h={"Authorization":"Bearer "+r.json()["token"]}
 cli=c.post("/api/registros/clientes",json={"data":{"nome":"Cliente Peça"}},headers=h).json()
 proc=c.post("/api/registros/processos",json={"data":{"numero_cnj":"0000022-34.2026.8.10.0001","cliente":"Cliente Peça","cliente_id":cli["id"],"vara":"1ª Vara Criminal","comarca":"Caxias/MA"}},headers=h).json()
 pdf=base64.b64encode(b"%PDF-1.4 teste").decode()
 a=c.post("/api/anexos",json={"processo_id":proc["id"],"processo":proc["numero_cnj"],"cliente":"Cliente Peça","descricao":"decisão","nome":"decisao.pdf","tipo":"application/pdf","conteudo_b64":pdf},headers=h)
 assert a.status_code==201,a.text
 buf=io.BytesIO()
 with zipfile.ZipFile(buf,"w") as z:z.writestr("word/document.xml","<x/>")
 docx=base64.b64encode(buf.getvalue()).decode()
 a2=c.post("/api/anexos",json={"processo_id":proc["id"],"nome":"minuta.docx","tipo":"application/vnd.openxmlformats-officedocument.wordprocessingml.document","conteudo_b64":docx},headers=h)
 assert a2.status_code==201,a2.text
 bad=c.post("/api/anexos",json={"processo_id":proc["id"],"nome":"falso.pdf","conteudo_b64":base64.b64encode(b"nao pdf").decode()},headers=h)
 assert bad.status_code==400
 lista=c.get(f"/api/anexos?processo_id={proc['id']}",headers=h).json()["items"]
 assert {x["nome"] for x in lista}>={"decisao.pdf","minuta.docx"} and all("conteudo_b64" not in x for x in lista)
 ia=c.post("/api/ia/rafael",json={"pergunta":"Monte a defesa","tipo_peca":"Defesa","processo_id":proc["id"],"fatos":"Cliente intimado em 10/01/2026."},headers=h)
 assert ia.status_code==200,ia.text;j=ia.json()
 assert "Rafael" in j["resposta"] and "Cliente Peça" in j["resposta"] and "não invento" in j["resposta"]
 peca=c.post("/api/pecas",json={"processo_id":proc["id"],"processo":proc["numero_cnj"],"cliente":"Cliente Peça","titulo":"Defesa teste","tipo":"Defesa","texto":j["resposta"],"html":"<p>Defesa</p>"},headers=h)
 assert peca.status_code==201,peca.text;pid=peca.json()["id"];assert peca.json()["palavras"]>20
 ed=c.put(f"/api/pecas/{pid}",json={"titulo":"Defesa teste v2","tipo":"Defesa","texto":"Texto final da peça para exportar.","html":"<p>Texto final</p>"},headers=h)
 assert ed.json()["titulo"]=="Defesa teste v2"
 exp=c.get(f"/api/pecas/{pid}/exportar?formato=docx",headers=h)
 assert exp.status_code==200 and exp.content.startswith(b"PK")
 with zipfile.ZipFile(io.BytesIO(exp.content)) as z:assert "Texto final" in z.read("word/document.xml").decode()
 txt=c.get(f"/api/pecas/{pid}/exportar?formato=txt",headers=h);assert "Texto final" in txt.text
 page=c.get("/").text
 for t in ["Anexos e ✍️ Editor de peça","Anexar arquivo (Word, PDF e outros)","editorPeca","Pesquisar / perguntar à IA Rafael","perguntarRafael","salvarPeca","exportarPeca","enviarAnexosPeca","menuFundo","Menu lateral deslizante com o dedo","fimSwipe","v4.20.3"]:assert t in page,t

def test_consulta_cep_correios_viacep(monkeypatch):
 import json as _json
 import app.main as main
 class Resp:
  def __enter__(self):return self
  def __exit__(self,*a):return False
  def read(self):return _json.dumps({"cep":"65600-000","logradouro":"Rua do Comércio","complemento":"","bairro":"Centro","localidade":"Caxias","uf":"MA","ibge":"2103000","ddd":"99"}).encode()
 monkeypatch.setattr(main.urllib.request,"urlopen",lambda req,timeout=0:Resp())
 r=c.post("/api/login",json={"username":"admin","password":"admin123"});h={"Authorization":"Bearer "+r.json()["token"]}
 d=c.get("/api/cep/65600-000",headers=h);assert d.status_code==200,d.text;j=d.json()
 assert j["cidade"]=="Caxias" and j["uf"]=="MA" and j["logradouro"]=="Rua do Comércio" and j["bairro"]=="Centro"
 assert "ViaCEP" in j["fonte"]
 assert c.get("/api/cep/123",headers=h).status_code==400
 assert c.get("/api/cep/65600000").status_code==401
 page=c.get("/").text
 for t in ["Consultar CEP (Correios)","cepStatus","/api/cep/","preenche endereço, cidade e UF automaticamente","v4.20.3"]:assert t in page,t
 assert page.count("Consultar CEP (Correios)")>=3

def test_crie_sua_ideia_menu_anexo_reparo():
 import base64
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 png=base64.b64encode(b"\x89PNG\r\n\x1a\n"+b"0"*40).decode()
 d=c.post("/api/minha-ideia",json={"texto":"erro na tela, segue print","anexo":{"nome":"print.png","conteudo_base64":png}},headers=h)
 assert d.status_code==201 and d.json()["status"]=="reparo"
 lista=c.get("/api/minha-ideia",headers=h).json()
 assert any((x.get("anexo") or {}).get("nome")=="print.png" for x in lista["items"])
 assert lista["ideias"] and lista["ideias"][0]["status"]=="reparo"
 assert c.post("/api/minha-ideia",json={"texto":"oi","anexo":{"nome":"x.txt","conteudo_base64":base64.b64encode(b"texto").decode()}},headers=h).status_code==400
 html=c.get("/").text
 assert "CRIE SUA IDEIA" in html and "crie_sua_ideia" in html and "btnCrieSuaIdeia" in html
 # botão é o último item do menu (depois de Suporte)
 assert html.index("🛟 Suporte") < html.index("['crie_sua_ideia'")

def test_painel_admin_gerador_link_demo_cadastro_cep():
 adm=c.post("/api/login",json={"username":"admin","password":"admin123"}).json()
 ha={"Authorization":"Bearer "+adm["token"]}
 g=c.post("/api-admin/gerar-link-demo",json={"nome":"Dra Link","email":"link@teste.com","whatsapp":"(99) 98888-7777","dias":14},headers=ha)
 assert g.status_code==200 and "convite=" in g.json()["link"] and g.json()["whatsapp_link"].startswith("https://wa.me/5599988887777")
 tok=g.json()["link"].split("convite=")[1]
 pre=c.get("/api/convite/"+tok).json();assert pre["nome"]=="Dra Link" and pre["dias"]==14
 assert c.get("/api/convite/token-falso").status_code==400
 r=c.post("/api/cadastro",json={"nome":"Dra Link","empresa":"Link Advocacia","email":"link@teste.com","whatsapp":"(99) 98888-7777","cep":"65600-000","endereco":"Rua A, Centro","cidade":"Caxias","uf":"MA","senha":"senha123","repita_senha":"senha123","desejo":"testar","convite":tok})
 assert r.status_code==201 and r.json()["demo"] and r.json()["dias_restantes"]==14
 h={"Authorization":"Bearer "+r.json()["token"]}
 assert c.post("/api-admin/gerar-link-demo",json={"nome":"x"},headers=h).status_code==403
 html=c.get("/").text
 for t in ["Painel administrativo","gerador de link DEMO","🔎📮 Correios","Repita a senha","Atalho na área de trabalho","Entrar com digital","(99) 99999-9999"]:
  assert t in html,t

def test_rafael_le_print_ocr_e_responde_pela_tela():
 import base64
 r=c.post("/api/login",json={"username":"admin","password":"admin123"})
 h={"Authorization":"Bearer "+r.json()["token"]}
 png=base64.b64encode(b"\x89PNG\r\n\x1a\n"+b"0"*40).decode()
 anexo={"nome":"print.png","conteudo_base64":png}
 # print da CONSULTA PROCESSUAL, sem texto: cita, reconhece a tela e orienta
 ocr="CONSULTA PROCESSUAL\nNúmero CNJ\nConsultar processo\nDataJud\nMandado"
 d=c.post("/api/minha-ideia",json={"texto":"","anexo":anexo,"anexo_ocr":ocr},headers=h).json()
 assert d["status"]=="duvida" and d["tipo"]=="duvida",d
 assert "Li seu print" in d["resposta"] and "CONSULTA PROCESSUAL" in d["resposta"]
 assert "Você está em a tela CONSULTA PROCESSUAL" in d["resposta"]
 assert "visão externa" not in d["resposta"] and "não vou fingir que vi" not in d["resposta"]
 assert d["anexo"]["ocr_texto"]==ocr
 lista=c.get("/api/minha-ideia",headers=h).json()
 assert any((x.get("anexo") or {}).get("ocr_texto")==ocr for x in lista["items"])
 # reconhece as outras telas do Advocacia pelo texto do print
 telas=[("Clientes\nNovo cliente\nPortal do cliente","a tela Clientes"),
  ("Processos\nNovo processo\nCentral do processo\nEditor de peça","a tela Processos"),
  ("Agenda e prazos\nAudiência\nNovo prazo\nCompromisso","a tela Agenda e prazos"),
  ("Financeiro\nHonorários\nContas a receber","a tela Financeiro/honorários"),
  ("Execução penal\nContratar defesa\nAção penal","a tela Execução penal"),
  ("PJe — cadastro do advogado\nTribunal do PJe\nCertificado A3","a tela do PJe"),
  ("Entrar\nNão sou cliente\nEsqueci a senha\nDEMO 14 dias","a tela de entrada/login")]
 for texto_ocr,tela in telas:
  d=c.post("/api/minha-ideia",json={"texto":"","anexo":anexo,"anexo_ocr":texto_ocr},headers=h).json()
  assert d["status"]=="duvida" and tela in d["resposta"],(tela,d)
 # erro legível no print -> reparo automático, com ou sem texto junto
 d=c.post("/api/minha-ideia",json={"texto":"","anexo":anexo,
  "anexo_ocr":"Erro ao salvar\nAlgo deu errado\nTentar novamente"},headers=h).json()
 assert d["status"]=="reparo" and "Li seu print" in d["resposta"]
 d=c.post("/api/minha-ideia",json={"texto":"o que faço aqui?","anexo":anexo,
  "anexo_ocr":"Erro ao salvar processo"},headers=h).json()
 assert d["status"]=="reparo" and "Li seu print" in d["resposta"]
 # print sem texto legível -> honesto, não finge, fica pendente p/ administrador
 d=c.post("/api/minha-ideia",json={"texto":"","anexo":anexo,"anexo_ocr":""},headers=h).json()
 assert d["status"]=="pendente" and "não consegui ler texto" in d["resposta"]
 assert "não vou fingir que li" in d["resposta"]
 # OCR sem anexo é ignorado; OCR gigante é recusado (max 12000)
 d=c.post("/api/minha-ideia",json={"texto":"quero tema verde","anexo_ocr":"CONSULTA PROCESSUAL"},headers=h).json()
 assert d["status"]=="feito" and d["anexo"] is None and "Li seu print" not in d["resposta"]
 assert c.post("/api/minha-ideia",json={"texto":"oi, segue print","anexo":anexo,"anexo_ocr":"x"*12001},headers=h).status_code==422
 assert c.get("/health").json()["versao"]=="4.20.3"
 html=c.get("/").text
 for m in ["lerPrintOCR","Rafael está lendo seu print","tesseract.js@5","anexo_ocr","createWorker('por')","v4.20.3"]:
  assert m in html,m
