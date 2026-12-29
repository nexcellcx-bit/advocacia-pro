"""ADVOCACIA PRO etapa 1 — IDEIA TECNOLOGIA.
Integrações judiciais/WhatsApp/bancárias só com credenciais oficiais, sem fingir.
IA jurídica gera rascunho local para revisão do advogado, sem inventar jurisprudência.
"""
import base64,hashlib,hmac,json,math,os,re,secrets,struct,threading,time,unicodedata,urllib.request,urllib.parse,urllib.error
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path
from cryptography.fernet import Fernet
from fastapi import FastAPI,Header,HTTPException,Request
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from sqlalchemy import Column,DateTime,Float,Integer,String,Text,create_engine,text
from sqlalchemy.orm import declarative_base,sessionmaker
BASE=Path(__file__).resolve().parent.parent;VERSAO="4.20.3"
DB=os.environ.get("DATABASE_URL",f"sqlite:///{BASE/'dados'/'advocacia.db'}")
for x in ("postgres://","postgresql://"):
 if DB.startswith(x):DB="postgresql+psycopg://"+DB[len(x):]
if DB.startswith("sqlite"):(BASE/"dados").mkdir(exist_ok=True)
SCHEMA=os.environ.get("DB_SCHEMA","advocacia_pro")
args={"options":f"-csearch_path={SCHEMA}"} if DB.startswith("postgresql") else {"check_same_thread":False}
engine=create_engine(DB,pool_pre_ping=True,connect_args=args);Session=sessionmaker(bind=engine);Base=declarative_base()
SECRET=os.environ.get("SECRET_KEY","dev-advocacia-pro");FERNET=Fernet(base64.urlsafe_b64encode(hashlib.sha256(SECRET.encode()).digest()))
MODULES={"processos","clientes","agenda","financeiro","documentos","modelos","atendimentos","publicacoes","movimentacoes","calculos","whatsapp","suporte","anexos","tarefas","advogados","certificados","execucao_penal","contratos","consultas","assinaturas","whatsapp_config","pecas"}
ROLES=["Administrador","Sócio","Advogado","Estagiário","Secretária","Financeiro","Cliente"]
INTEGRACOES=["DataJud","PJe","eproc","Projudi","e-SAJ","DJEN","Domicílio Judicial Eletrônico","Diários Oficiais","STF","STJ","WhatsApp Business","Mercado Pago","Banco/Asaas","Google Calendar","ICP-Brasil","IA externa (OpenAI/compatível)"]
def now():return datetime.now(timezone.utc)
def hp(p):
 s=secrets.token_hex(16);return s+"$"+hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex()
def cp(p,h):
 try:s,x=h.split("$");return hmac.compare_digest(x,hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex())
 except Exception:return False
class User(Base):
 __tablename__="users";permissions=Column(Text,default="");mfa_secret_enc=Column(Text,default="");mfa_enabled=Column(Integer,default=0);id=Column(Integer,primary_key=True);username=Column(String(160),unique=True);name=Column(String(160),default="");email=Column(String(160),default="");whatsapp=Column(String(30),default="");company=Column(String(160),default="");cep=Column(String(12),default="");endereco=Column(Text,default="");cidade=Column(String(120),default="");uf=Column(String(2),default="");password_hash=Column(String(200));role=Column(String(30),default="Cliente");tenant_id=Column(Integer,default=0);theme=Column(String(30),default="");trial_expires_at=Column(DateTime(timezone=True));active=Column(Integer,default=1);created_at=Column(DateTime(timezone=True),default=now)
class Record(Base):
 __tablename__="records";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);module=Column(String(40),index=True);data=Column(Text,default="{}");created_at=Column(DateTime(timezone=True),default=now);updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Integration(Base):
 __tablename__="integrations";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);name=Column(String(80));identifier=Column(String(160),default="");credentials_enc=Column(Text,default="");status=Column(String(60),default="não conectado")
class Idea(Base):
 __tablename__="ideas";id=Column(Integer,primary_key=True);user_id=Column(Integer);tenant_id=Column(Integer);texto=Column(Text);status=Column(String(30),default="pendente");created_at=Column(DateTime(timezone=True),default=now)
class Audit(Base):
 __tablename__="audit";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);user_id=Column(Integer);acao=Column(String(120));detalhe=Column(Text,default="");created_at=Column(DateTime(timezone=True),default=now)
class Chat(Base):
 __tablename__="chat";id=Column(Integer,primary_key=True);user_id=Column(Integer);sender=Column(String(20));texto=Column(Text);anexo_nome=Column(String(200),default="");anexo_tipo=Column(String(40),default="");anexo_b64=Column(Text,default="");ocr_text=Column(Text,default="");created_at=Column(DateTime(timezone=True),default=now)
class PushSub(Base):
 __tablename__="push_subscriptions";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);user_id=Column(Integer);cliente_id=Column(Integer,default=0);cliente_nome=Column(String(160),default="");endpoint=Column(Text);p256dh=Column(Text,default="");auth_key=Column(Text,default="");user_agent=Column(Text,default="");horario=Column(String(5),default="08:00");bip=Column(Integer,default=1);ativo=Column(Integer,default=1);ultimo_diario=Column(String(10),default="");created_at=Column(DateTime(timezone=True),default=now);updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class PushNotif(Base):
 __tablename__="push_notificacoes";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);cliente_id=Column(Integer,default=0);cliente_nome=Column(String(160),default="");tipo=Column(String(30),default="diario");titulo=Column(String(200));corpo=Column(Text,default="");data_ref=Column(String(10),default="");created_at=Column(DateTime(timezone=True),default=now)
class PushConfig(Base):
 __tablename__="push_config";id=Column(Integer,primary_key=True);private_enc=Column(Text);public_b64=Column(Text)
if DB.startswith("postgresql"):
 with engine.begin() as c:c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
Base.metadata.create_all(engine)
for _tab,_col,_typ in (("users","cep","TEXT DEFAULT ''"),("users","endereco","TEXT DEFAULT ''"),("users","cidade","TEXT DEFAULT ''"),("users","uf","TEXT DEFAULT ''"),("chat","anexo_nome","TEXT DEFAULT ''"),("chat","anexo_tipo","TEXT DEFAULT ''"),("chat","anexo_b64","TEXT DEFAULT ''"),("chat","ocr_text","TEXT DEFAULT ''"),("users","permissions","TEXT DEFAULT ''"),("users","mfa_secret_enc","TEXT DEFAULT ''"),("users","mfa_enabled","INTEGER DEFAULT 0")):
 try:
  with engine.begin() as c:c.execute(text(f"ALTER TABLE {_tab} ADD COLUMN IF NOT EXISTS {_col} {_typ}" if DB.startswith("postgresql") else f"ALTER TABLE {_tab} ADD COLUMN {_col} {_typ}"))
 except Exception:pass
with Session() as s:
 _adm=s.query(User).filter_by(username="admin").first();_ap=os.environ.get("ADMIN_PASSWORD") or ("" if DB.startswith("postgresql") else "admin123")
 if not _adm and _ap:s.add(User(username="admin",company="IDEIA TECNOLOGIA",password_hash=hp(_ap),role="Administrador",tenant_id=0))
 elif _adm and os.environ.get("ADMIN_PASSWORD") and not cp(_ap,_adm.password_hash):_adm.password_hash=hp(_ap)
 s.commit()
app=FastAPI(title="ADVOCACIA PRO");attempts=defaultdict(list)
def _aware(dt):return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
def token(u):
 p={"sub":u.username,"exp":int(time.time())+30*86400};b=base64.urlsafe_b64encode(json.dumps(p).encode()).decode().rstrip("=");return b+"."+hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()
def auth(h):
 if not h or not h.startswith("Bearer "):raise HTTPException(401,"Entre para continuar")
 try:b,sig=h[7:].split(".",1)
 except Exception:raise HTTPException(401,"Sessão inválida")
 if not hmac.compare_digest(sig,hmac.new(SECRET.encode(),b.encode(),hashlib.sha256).hexdigest()):raise HTTPException(401,"Sessão inválida")
 p=json.loads(base64.urlsafe_b64decode(b+"="*(-len(b)%4)))
 if p["exp"]<time.time():raise HTTPException(401,"Sessão expirada. Entre de novo.")
 with Session() as s:
  u=s.query(User).filter_by(username=p["sub"]).first()
  if not u or not u.active:raise HTTPException(403,"Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
  return {"uid":u.id,"sub":u.username,"role":u.role,"tenant_id":u.tenant_id,"permissions":u.permissions or ""}
def tenant(p):return 0 if p["role"]=="Administrador" else p["tenant_id"]
def audit(s,p,acao,detalhe=""):
 try:s.add(Audit(tenant_id=tenant(p),user_id=p.get("uid"),acao=acao,detalhe=str(detalhe)[:500]))
 except Exception:pass
def check_module(p,module,write=False):
 if p["role"]=="Administrador":return
 if write and module=="certificados" and p["role"] not in ("Sócio","Advogado","Cliente"):raise HTTPException(403,"Certificado é do advogado responsável.")
 if p.get("tenant_id")==p.get("uid"):return
 try:perms=json.loads(p.get("permissions") or "{}")
 except Exception:perms={}
 if perms.get(module) is False:raise HTTPException(403,"Sem permissão para este módulo.")
 if p["role"]=="Cliente" and module not in ("documentos","suporte"):raise HTTPException(403,"Cliente acessa pelo portal do cliente.")
 if write and p["role"]=="Estagiário" and module in ("financeiro",):raise HTTPException(403,"Estagiário não altera o financeiro.")
def payload(u):
 exp=_aware(u.trial_expires_at) if u.trial_expires_at else None;demo=bool(exp and exp>now() and u.role!="Administrador")
 return {"token":token(u),"usuario":u.username,"nome":u.name or "","empresa":u.company,"role":u.role,"papel":u.role,"is_admin":u.role=="Administrador","tenant_id":u.tenant_id,"theme":u.theme or "","demo":demo,"dias_restantes":max(math.ceil((exp-now()).total_seconds()/86400),0) if demo else None,"versao":VERSAO}
class Login(BaseModel):username:str;password:str;mfa_code:str=""
class Cadastro(BaseModel):nome:str;empresa:str;email:str;whatsapp:str;senha:str;repita_senha:str;desejo:str="";cep:str="";endereco:str="";cidade:str="";uf:str="";convite:str=""
class RecordIn(BaseModel):data:dict
class IntegrationIn(BaseModel):name:str;identifier:str="";credentials:str=""
class AnexoIdeiaIn(BaseModel):nome:str="print";conteudo_base64:str=""
class IdeaIn(BaseModel):texto:str=Field(default="",max_length=2000);anexo:AnexoIdeiaIn|None=None;anexo_ocr:str=Field(default="",max_length=12000)
class ThemeIn(BaseModel):theme:str
class IaIn(BaseModel):tipo:str="minuta";assunto:str;fatos:str="";pedido:str=""
class UserIn(BaseModel):nome:str;email:str;senha:str;papel:str="Advogado"
@app.get("/health")
def health():return {"ok":True,"sistema":"ADVOCACIA PRO","versao":VERSAO}
@app.get("/api/cep/{cep}")
def consultar_cep(cep:str,authorization:str=Header(None)):
 auth(authorization)
 digitos=re.sub(r"\D","",cep or "")
 if len(digitos)!=8:raise HTTPException(400,"Digite o CEP com 8 números.")
 req=urllib.request.Request(f"https://viacep.com.br/ws/{digitos}/json/",headers={"Accept":"application/json","User-Agent":"AdvocaciaPro-IDEIA/4.20"})
 try:
  with urllib.request.urlopen(req,timeout=12) as r:d=json.loads(r.read().decode("utf-8"))
 except Exception:raise HTTPException(502,"Não consegui consultar o CEP (ViaCEP) agora. Confira a internet e tente de novo.")
 if d.get("erro"):raise HTTPException(404,"CEP não encontrado na base de CEPs (ViaCEP). Confira os números.")
 return {"cep":d.get("cep",digitos),"logradouro":d.get("logradouro",""),"complemento":d.get("complemento",""),"bairro":d.get("bairro",""),"cidade":d.get("localidade",""),"uf":d.get("uf",""),"ibge":d.get("ibge",""),"ddd":d.get("ddd",""),"fonte":"ViaCEP (base pública de CEPs)"}
@app.get("/")
def home():return FileResponse(BASE/"static/index.html")
@app.post("/api/login")
def login(b:Login,request:Request):
 ip=request.client.host if request.client else "?";agora=time.time();attempts[ip]=[t for t in attempts[ip] if agora-t<900]
 if len(attempts[ip])>=10:raise HTTPException(429,"Muitas tentativas. Aguarde 15 minutos.")
 with Session() as s:
  ident=b.username.strip().lower();u=s.query(User).filter((User.username==ident)|((User.email==ident)&(User.email!=""))).first() if ident else None
  if not u or not(cp(b.password,u.password_hash) or cp(b.password.strip(),u.password_hash)):
   attempts[ip].append(agora);raise HTTPException(401,"Usuário ou senha incorretos.")
  if not u.active:raise HTTPException(403,"Acesso bloqueado. Fale com a IDEIA TECNOLOGIA.")
  if getattr(u,"mfa_enabled",0):
   if not b.mfa_code:raise HTTPException(401,"Digite o código de dois fatores do aplicativo autenticador.")
   if not totp_ok(FERNET.decrypt(u.mfa_secret_enc.encode()).decode(),b.mfa_code):raise HTTPException(401,"Código de dois fatores incorreto.")
  audit(s,{"uid":u.id,"role":u.role,"tenant_id":u.tenant_id},"login");s.commit()
  return payload(u)
@app.get("/api/me")
def me(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  d=payload(s.query(User).filter_by(username=p["sub"]).first());d.pop("token",None);return d

def _convite_token(d):
 b=base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=");return b+"."+hmac.new(SECRET.encode(),("convite:"+b).encode(),hashlib.sha256).hexdigest()
def _convite_ler(t):
 try:b,sig=t.split(".",1)
 except Exception:raise HTTPException(400,"Link de convite inválido.")
 if not hmac.compare_digest(sig,hmac.new(SECRET.encode(),("convite:"+b).encode(),hashlib.sha256).hexdigest()):raise HTTPException(400,"Link de convite inválido.")
 d=json.loads(base64.urlsafe_b64decode(b+"="*(-len(b)%4)))
 if d.get("exp",0)<time.time():raise HTTPException(400,"Link de convite vencido. Peça um novo link ao administrador.")
 return d
class ConviteIn(BaseModel):nome:str="";email:str="";whatsapp:str="";dias:int=14
@app.post("/api-admin/gerar-link-demo")
def gerar_link_demo(b:ConviteIn,request:Request,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só o administrador IDEIA gera link DEMO.")
 dias=max(1,min(int(b.dias or 14),60));whats=re.sub(r"\D","",b.whatsapp or "")
 d={"nome":b.nome.strip(),"email":b.email.strip().lower(),"whatsapp":whats,"dias":dias,"exp":int(time.time())+30*86400}
 base=str(request.base_url).rstrip("/");link=base+"/?teste=1&convite="+_convite_token(d)
 audit_tok=None
 with Session() as s:audit(s,p,"gerar link demo",d["email"] or d["nome"] or "sem identificação");s.commit()
 msg="Olá"+((" "+d["nome"].split()[0]) if d["nome"] else "")+"! Segue seu link para testar o ADVOCACIA PRO (IDEIA TECNOLOGIA) por "+str(dias)+" dias grátis:\n\n"+link+"\n\nToque em NÃO SOU CLIENTE, confira nome, e-mail e WhatsApp, informe o CEP e crie sua senha. Seu painel é separado e isolado: só você vê os dados do seu escritório."
 return {"link":link,"dias":dias,"mensagem":msg,"whatsapp_link":("https://wa.me/55"+whats+"?text="+urllib.parse.quote(msg)) if len(whats) in (10,11) else ""}
@app.get("/api/convite/{token}")
def convite_dados(token:str):
 d=_convite_ler(token);return {"nome":d.get("nome",""),"email":d.get("email",""),"whatsapp":d.get("whatsapp",""),"dias":d.get("dias",14)}
@app.post("/api/cadastro",status_code=201)
def cadastro(b:Cadastro,request:Request):
 ip=request.client.host if request.client else "?";agora=time.time();chave="cadastro:"+ip;attempts[chave]=[t for t in attempts[chave] if agora-t<3600]
 if len(attempts[chave])>=5:raise HTTPException(429,"Muitos cadastros deste aparelho. Aguarde 1 hora.")
 email=b.email.strip().lower()
 if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):raise HTTPException(400,"Digite um e-mail válido.")
 whats=re.sub(r"\D","",b.whatsapp)
 if whats.startswith("55") and len(whats) in (12,13):whats=whats[2:]
 if len(whats) not in (10,11):raise HTTPException(400,"Digite o WhatsApp com DDD.")
 if not b.nome.strip() or not b.empresa.strip() or not b.desejo.strip():raise HTTPException(400,"Preencha nome, escritório e o que você deseja.")
 if b.senha!=b.repita_senha:raise HTTPException(400,"As senhas não conferem.")
 if len(b.senha)<8 or not any(c.isalpha() for c in b.senha) or not any(c.isdigit() for c in b.senha):raise HTTPException(400,"Senha com pelo menos 8 caracteres, letras e números.")
 with Session() as s:
  if s.query(User).filter((User.username==email)|(User.email==email)).first():raise HTTPException(409,"Este e-mail já tem cadastro. Toque em Entrar.")
  if s.query(User).filter_by(whatsapp=whats).first():raise HTTPException(409,"Este WhatsApp já tem cadastro. Toque em Entrar.")
  dias=_convite_ler(b.convite).get("dias",14) if b.convite else 14
  u=User(username=email,name=b.nome.strip(),email=email,whatsapp=whats,company=b.empresa.strip(),cep=re.sub(r"\D","",b.cep or "")[:8],endereco=b.endereco.strip(),cidade=b.cidade.strip(),uf=b.uf.strip().upper()[:2],password_hash=hp(b.senha),role="Cliente",trial_expires_at=now()+timedelta(days=int(dias)))
  s.add(u);s.flush();u.tenant_id=u.id;s.add(Idea(user_id=u.id,tenant_id=u.id,texto=b.desejo.strip()));s.commit();attempts[chave].append(agora);return payload(u)
def rec(r):
 d=json.loads(r.data or "{}");
 for k in list(d):
  if k in ("token_enc","senha","password","chave_privada","pje_senha","pje_pfx","certificado_senha"):d.pop(k)
 d.update({"id":r.id,"module":r.module});return d
@app.get("/api/dashboard")
def dashboard(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  rows=s.query(Record).filter_by(tenant_id=tid).all();by={m:[rec(r) for r in rows if r.module==m] for m in MODULES}
  hoje=now().date().isoformat()
  prazos=[a for a in by["agenda"] if a.get("tipo")=="prazo" and str(a.get("data",""))>=hoje]
  receber=sum(float(f.get("valor") or 0) for f in by["financeiro"] if f.get("tipo")=="receber" and f.get("status")!="pago")
  return {"processos_ativos":len([x for x in by["processos"] if x.get("status")!="encerrado"]),"clientes":len(by["clientes"]),"prazos_proximos":sorted(prazos,key=lambda x:x.get("data",""))[:5],"audiencias":[a for a in by["agenda"] if a.get("tipo")=="audiência"][:5],"compromissos_hoje":[a for a in by["agenda"] if a.get("data")==hoje],"honorarios_receber":receber,"documentos":len(by["documentos"])}
@app.get("/api/registros/{module}")
def listar(module:str,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization);check_module(p,module)
 with Session() as s:return {"items":[rec(r) for r in s.query(Record).filter_by(tenant_id=tenant(p),module=module).order_by(Record.id.desc()).all()]}
@app.post("/api/registros/{module}",status_code=201)
def criar(module:str,b:RecordIn,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization);check_module(p,module,True);d=dict(b.data)
 if module=="processos":
  num=re.sub(r"\D","",str(d.get("numero_cnj","")))
  if num and len(num)!=20:raise HTTPException(400,"Número CNJ precisa ter 20 dígitos.")
  if num:d["numero_cnj"]=f"{num[:7]}-{num[7:9]}.{num[9:13]}.{num[13]}.{num[14:16]}.{num[16:]}"
 if module=="clientes":
  d.setdefault("portal_token",secrets.token_urlsafe(18))
  doc=re.sub(r"\D","",str(d.get("documento","")))
  if doc:
   with Session() as _s:
    for _r in _s.query(Record).filter_by(tenant_id=tenant(p),module="clientes").all():
     if re.sub(r"\D","",str(json.loads(_r.data).get("documento","")))==doc:raise HTTPException(409,"Cliente já cadastrado com este CPF/CNPJ.")
 if module=="certificados":
  for k in list(d):
   if any(x in k.lower() for x in ("senha","password","chave_privada","pfx","p12","token")):d.pop(k)
  d["aviso"]="Só metadados: nunca envie certificado ou senha pelo chat/WhatsApp; A1/A3 só em cofre/assinador autorizado."
 if module=="advogados" and d.get("oab"):
  d["oab"]=str(d["oab"]).strip().upper()
 with Session() as s:
  r=Record(tenant_id=tenant(p),module=module,data=json.dumps(d,ensure_ascii=False));s.add(r);audit(s,p,"criar "+module);s.commit();return rec(r)
@app.patch("/api/registros/{module}/{rid}")
def editar(module:str,rid:int,b:RecordIn,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization);check_module(p,module,True)
 with Session() as s:
  r=s.query(Record).filter_by(id=rid,tenant_id=tenant(p),module=module).first()
  if not r:raise HTTPException(404,"Registro não encontrado")
  d=json.loads(r.data);d.update(b.data);r.data=json.dumps(d,ensure_ascii=False);audit(s,p,"editar "+module,rid);s.commit();return rec(r)
@app.delete("/api/registros/{module}/{rid}")
def excluir(module:str,rid:int,authorization:str|None=Header(None)):
 if module not in MODULES:raise HTTPException(404,"Módulo não encontrado")
 p=auth(authorization);check_module(p,module,True)
 with Session() as s:
  r=s.query(Record).filter_by(id=rid,tenant_id=tenant(p),module=module).first()
  if not r:raise HTTPException(404,"Registro não encontrado")
  audit(s,p,"excluir "+module,rid);s.delete(r);s.commit();return {"ok":True}
def _portal_dados(portal_token):
 with Session() as s:
  cli=None
  for r in s.query(Record).filter_by(module="clientes").all():
   if json.loads(r.data).get("portal_token")==portal_token:cli=r;break
  if not cli:raise HTTPException(404,"Link do portal inválido")
  nome=json.loads(cli.data).get("nome","Cliente")
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=cli.tenant_id).all()]
  def do_cliente(x):return x.get("cliente")==nome
  procs=[x for x in rows if x["module"]=="processos" and do_cliente(x)]
  fins=[x for x in rows if x["module"]=="financeiro" and do_cliente(x)]
  ag=[x for x in rows if x["module"]=="agenda" and (do_cliente(x) or any(x.get("processo")==pr.get("numero_cnj") for pr in procs))]
  movs=[x for x in rows if x["module"] in ("movimentacoes","publicacoes") and any(str(x.get("processo_id") or "")==str(pr["id"]) or x.get("processo")==pr.get("numero_cnj") for pr in procs)]
  docs=[x for x in rows if x["module"]=="documentos" and do_cliente(x)]
  for x in procs+fins+ag+movs+docs:x.pop("portal_token",None);x.pop("conteudo_b64",None)
  return {"cliente":nome,"tenant_id":cli.tenant_id,"processos":procs,"honorarios":fins,"agenda":ag,"movimentacoes":movs,"documentos":docs,
  "aviso":"As informações exibidas são as cadastradas e autorizadas pelo escritório. Monitoramento automático em tribunais depende de integração oficial autorizada."}
@app.get("/portal/{portal_token}/dados")
def portal_dados(portal_token:str):
 d=_portal_dados(portal_token);d.pop("tenant_id",None);return d
class PortalMsg(BaseModel):mensagem:str=Field(max_length=2000)
@app.post("/portal/{portal_token}/mensagem",status_code=201)
def portal_mensagem(portal_token:str,b:PortalMsg):
 d=_portal_dados(portal_token)
 if not b.mensagem.strip():raise HTTPException(400,"Escreva a mensagem.")
 with Session() as s:
  r=Record(tenant_id=d["tenant_id"],module="suporte",data=json.dumps({"assunto":"Mensagem do portal do cliente","descricao":b.mensagem.strip(),"cliente":d["cliente"],"status":"novo"},ensure_ascii=False))
  s.add(r);s.commit();return {"ok":True,"aviso":"Mensagem enviada ao escritório."}
@app.get("/portal/{portal_token}")
def portal(portal_token:str):
 from fastapi.responses import HTMLResponse
 import html as _h
 d=_portal_dados(portal_token)
 def lista(items,titulo,vazio,fmt):
  return f"<section class=card><h2>{titulo}</h2>"+("".join(fmt(x) for x in items) or f"<p class=mut>{vazio}</p>")+"</section>"
 def proc(x):return f"<article><h3>{_h.escape(str(x.get('numero_cnj') or 'Processo'))}</h3><p>{_h.escape(str(x.get('area') or ''))} · {_h.escape(str(x.get('fase') or ''))} · <b>{_h.escape(str(x.get('status') or 'em andamento'))}</b></p><p class=mut>{_h.escape(str(x.get('tribunal') or ''))} {_h.escape(str(x.get('vara') or ''))}</p></article>"
 def fin(x):return f"<article><p><b>{_h.escape(str(x.get('descricao') or 'Honorários'))}</b> — R$ {float(x.get('valor') or 0):,.2f}</p><p class=mut>Vencimento: {_h.escape(str(x.get('vencimento') or '-'))} · Situação: {_h.escape(str(x.get('status') or 'aberto'))}</p></article>"
 def ag(x):return f"<article><p><b>{_h.escape(str(x.get('titulo') or x.get('tipo') or 'Compromisso'))}</b></p><p class=mut>{_h.escape(str(x.get('data') or ''))} {_h.escape(str(x.get('hora') or ''))}</p></article>"
 def mov(x):return f"<article><p><b>{_h.escape(str(x.get('titulo') or x.get('resumo') or 'Movimentação'))}</b></p><p class=mut>{_h.escape(str(x.get('data') or ''))} — {_h.escape(str(x.get('descricao') or x.get('resumo') or ''))}</p></article>"
 page=f"""<!doctype html><html lang=pt-BR><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Portal do Cliente — ADVOCACIA PRO</title>
<style>body{{font-family:system-ui,Arial;margin:0;background:#eef1f7;color:#16233c}}header{{background:#0a1f44;color:#fff;padding:22px}}header b{{color:#c9a227}}main{{max-width:860px;margin:auto;padding:16px}}.card{{background:#fff;border:1px solid #dbe2ef;border-radius:14px;padding:16px;margin:12px 0}}article{{border-bottom:1px solid #e5eaf3;padding:10px 0}}.mut{{color:#64748f}}textarea{{width:100%;box-sizing:border-box;padding:12px;border-radius:9px;border:1px solid #dbe2ef;font-size:16px}}button{{background:#c9a227;border:0;border-radius:9px;padding:12px 16px;font-weight:800}}</style></head>
<body><header><h1>ADVOCACIA <b>PRO</b></h1><p>Portal do cliente</p></header><main>
<section class=card><h2>Olá, {_h.escape(d['cliente'])}</h2><p class=mut>{_h.escape(d['aviso'])}</p></section>
{lista(d['processos'],'Meus processos','Nenhum processo vinculado ainda.',proc)}
{lista(d['movimentacoes'],'Movimentações autorizadas','Nenhuma movimentação exibida ainda.',mov)}
{lista(d['agenda'],'Audiências e compromissos','Nenhum compromisso agendado.',ag)}
{lista(d['honorarios'],'Honorários e pagamentos','Nenhum lançamento para você.',fin)}
<section class=card><h2>Falar com o escritório</h2><textarea id=m rows=4 placeholder='Escreva sua mensagem'></textarea><p><button onclick=enviar()>Enviar mensagem</button></p><p id=ok class=mut></p></section>
<p class=mut>IDEIA TECNOLOGIA · Seus dados são exibidos só neste link pessoal. Não compartilhe.</p></main>
<script>async function enviar(){{let r=await fetch(location.pathname+'/mensagem',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{mensagem:m.value}})}});let d=await r.json();ok.textContent=r.ok?d.aviso:(d.detail||'Erro');if(r.ok)m.value=''}}</script>
</body></html>"""
 return HTMLResponse(page)
@app.post("/api/ia/minuta")
def ia(b:IaIn,authorization:str|None=Header(None)):
 auth(authorization)
 texto=(f"RASCUNHO — REVISÃO OBRIGATÓRIA DO ADVOGADO RESPONSÁVEL\n\n{b.tipo.upper()}: {b.assunto}\n\n"
        f"Fatos informados:\n{b.fatos or '[completar]'}\n\nPedido:\n{b.pedido or '[completar]'}\n\n"
        "Fundamentação: [o advogado deve inserir legislação e jurisprudência conferidas em fontes oficiais — nada foi inventado aqui.]\n")
 return {"rascunho":texto,"aviso":"Rascunho local sem fonte externa. Não contém jurisprudência inventada; revise e fundamente antes de usar."}
@app.get("/api/integracoes")
def integracoes(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"] in ("Estagiário","Secretária") or (p["role"]=="Cliente" and p.get("tenant_id")!=p.get("uid")):raise HTTPException(403,"Integrações são do administrador/advogado responsável.")
 with Session() as s:
  rows={r.name:r for r in s.query(Integration).filter_by(tenant_id=tenant(p)).all()}
  return {"items":[{"name":n,"identifier":rows[n].identifier if n in rows else "","status":rows[n].status if n in rows else "não conectado","credenciais_salvas":bool(rows[n].credentials_enc) if n in rows else False} for n in INTEGRACOES]}
@app.put("/api/integracoes")
def salvar_int(b:IntegrationIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.name not in INTEGRACOES:raise HTTPException(400,"Integração inválida")
 with Session() as s:
  r=s.query(Integration).filter_by(tenant_id=tenant(p),name=b.name).first() or Integration(tenant_id=tenant(p),name=b.name)
  r.identifier=b.identifier
  if b.credentials:r.credentials_enc=FERNET.encrypt(b.credentials.encode()).decode()
  r.status="credenciais salvas — aguardando validação oficial" if (r.credentials_enc or b.identifier) else "não conectado"
  s.add(r);s.commit();return {"ok":True,"status":r.status,"aviso":"Nenhuma integração é fingida: só funciona após validação/contratação oficial."}
@app.get("/api/usuarios")
def usuarios(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]=="Cliente":raise HTTPException(403,"Cliente não acessa a equipe.")
 with Session() as s:
  q=s.query(User) if p["role"]=="Administrador" else s.query(User).filter_by(tenant_id=p["tenant_id"])
  return {"items":[{"id":u.id,"nome":u.name,"email":u.email,"papel":u.role,"empresa":u.company,"ativo":bool(u.active)} for u in q.all()],"papeis":ROLES}
@app.post("/api/usuarios",status_code=201)
def criar_usuario(b:UserIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"] not in ("Administrador","Cliente","Advogado"):raise HTTPException(403,"Sem permissão para criar usuários.")
 if b.papel not in ROLES:raise HTTPException(400,"Papel inválido")
 if b.papel=="Administrador" and p["role"]!="Administrador":raise HTTPException(403,"Usuário comum não cria conta administrativa.")
 if p["role"]=="Advogado" and b.papel in ("Administrador","Sócio"):raise HTTPException(403,"Sem permissão para este papel.")
 email=b.email.strip().lower()
 with Session() as s:
  if s.query(User).filter_by(username=email).first():raise HTTPException(409,"E-mail já cadastrado")
  u=User(username=email,name=b.nome,email=email,password_hash=hp(b.senha),role=b.papel,tenant_id=tenant(p),company="")
  s.add(u);s.commit();return {"id":u.id,"nome":u.name,"papel":u.role}
@app.post("/api/tema")
def tema(b:ThemeIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(id=p["uid"]).first();u.theme=b.theme;s.commit();return {"ok":True,"theme":b.theme}
def rafael(texto):
 t=texto.lower()
 if any(x in t for x in ("verde","azul","cor","tema")):
  cor="verde" if "verde" in t else "azul" if "azul" in t else "dourado"
  return (f"Feito! ✅ Tema {cor} aplicado só na sua conta.", "feito", cor)
 if any(x in t for x in ("erro","bug","não funciona","nao funciona","travou")):
  return ("Registrei como reparo de erro. 🔧 Erro/bug o Rafael repara automaticamente, sem autorização do administrador, e avisa aqui quando estiver reparado.","reparo",None)
 if any(x in t for x in ("processo","prazo","agenda","cliente","honorário","honorario","documento","portal","cnj","audiência","audiencia")):
  return ("Posso ajudar no sistema: cadastre o processo com número CNJ, acompanhe prazos na Agenda e honorários no Financeiro. Mudança de formulário/programação aguarda o administrador Renilson autorizar.","duvida",None)
 return ("Encaminhei ao administrador Renilson. Meu atendimento é só sistema, configuração e programação do ADVOCACIA PRO.","pendente",None)
def _anexo_ideia(b):
 if not b.anexo or not b.anexo.conteudo_base64:return ("","","")
 raw=b.anexo.conteudo_base64.split(",",1)[-1]
 try:dados=base64.b64decode(raw,validate=True)
 except Exception:raise HTTPException(400,"Anexo inválido. Envie foto/print JPG, PNG ou WebP.")
 if len(dados)>3*1024*1024:raise HTTPException(400,"Anexo maior que 3 MB. Envie uma foto/print menor.")
 tipo="image/jpeg" if dados[:3]==b"\xff\xd8\xff" else "image/png" if dados[:8]==b"\x89PNG\r\n\x1a\n" else "image/webp" if dados[:4]==b"RIFF" and dados[8:12]==b"WEBP" else ""
 if not tipo:raise HTTPException(400,"Só aceito foto/print JPG, PNG ou WebP no chat.")
 return (re.sub(r"[^\w. -]","_",b.anexo.nome or "print")[:120],tipo,base64.b64encode(dados).decode())
# Rafael lê o print: OCR português feito no aparelho do cliente
# (Tesseract.js no navegador) e o texto lido vem em anexo_ocr. Sem texto
# legível, o Rafael diz honestamente que não leu — nunca finge que viu.
def _sem_acento(t):
 return "".join(c for c in unicodedata.normalize("NFKD",(t or "").lower()) if not unicodedata.combining(c))
def _limpar_ocr(ocr):
 linhas=[]
 for linha in re.split(r"[\r\n]+",ocr or ""):
  linha=re.sub(r"\s+"," ",linha).strip(" |•·")
  if len(linha)>=3 and linha not in linhas:linhas.append(linha[:160])
 return linhas[:60]
_TELAS_PRINT=[
 (("consulta processual","consultar processo","numero cnj","datajud","djen","mandado","consulta externa"),
  "a tela CONSULTA PROCESSUAL",
  "Nela você consulta processo de verdade fora do sistema: informe o número CNJ (ou CPF/CNPJ na consulta) e toque em consultar — a busca vai ao CNJ/DJEN/DataJud e mostra o resultado detalhado, com mandado destacado. Se não encontrar, confira os 20 números do CNJ."),
 (("execucao penal","contratar defesa","defesa criminal","acao penal","reeducando","remicao","progressao de regime"),
  "a tela Execução penal",
  "Aí contrata a defesa criminal: pesquise o cliente já cadastrado pela lupa, escolha o advogado (OAB), informe a ação penal e os honorários; ao contratar, gera contrato e procuração para imprimir ou enviar o link/QR do IDEIA CERT para o cliente assinar."),
 (("pje","pjeoffice","certificado a1","certificado a3","tribunal do pje","login do pje"),
  "a tela do PJe (cadastro do advogado)",
  "Aí é o cadastro do PJe do advogado: tribunal, login (sem a senha), grau e certificado A1/A3 com validade. Senha e arquivo PFX nunca são pedidos nem guardados; o acesso é no PJe oficial do tribunal, com o número CNJ copiado para colar."),
 (("honorarios","financeiro","contas a receber","contas a pagar","acordo de honorarios","receber","pagar"),
  "a tela Financeiro/honorários",
  "Aí ficam honorários e contas a receber/pagar do escritório: lance valor, vencimento e cliente; o acordo de honorários pode ser gerado e impresso. Baixa só quando o pagamento confirmar."),
 (("agenda e prazos","novo prazo","audiencia","compromisso","prazos","agenda"),
  "a tela Agenda e prazos",
  "Aí ficam prazos, audiências e compromissos: cadastre com data e o sistema avisa na véspera (push/bip neste aparelho, se ativado). Confira o prazo no processo antes de protocolar."),
 (("novo processo","central do processo","editor de peca","linha do tempo","anexos do processo","processos"),
  "a tela Processos",
  "Aí ficam os processos do escritório: cadastre com o número CNJ e abra a central do processo para ver linha do tempo, anexos (Word/PDF), editor de peça e a IA Rafael. O botão Abrir PJe leva ao tribunal com o número copiado."),
 (("novo cliente","cadastro do cliente","portal do cliente","push deste cliente","consultar cep","clientes"),
  "a tela Clientes",
  "Aí fica o cadastro do cliente: nome, CPF/CNPJ, WhatsApp (99) 99999-9999 e endereço com o CEP dos Correios preenchendo cidade/UF. Do cadastro você abre o portal do cliente e os processos dele."),
 (("nao sou cliente","entrar com digital","esqueci a senha","repita a senha","atalho na area de trabalho","login","senha","entrar","demo"),
  "a tela de entrada/login",
  "Entre com e-mail/usuário e senha (o olhinho mostra a senha), com digital/rosto deste aparelho se já cadastrou, ou toque em NÃO SOU CLIENTE para o DEMO de 14 dias. Não mande senha aqui no chat."),
]
def _analise_print(ocr):
 linhas=_limpar_ocr(ocr);texto=" ".join(linhas);t=_sem_acento(texto)
 # tela com mais sinais no print vence (menu lateral aparece em todas)
 tela=orientacao="";melhor=0
 for chaves,nome,ajuda in _TELAS_PRINT:
  pontos=sum(1 for k in chaves if k in t)
  if pontos>melhor:melhor,tela,orientacao=pontos,nome,ajuda
 erro=any(k in t for k in ("erro","algo deu errado","travou","nao funciona","falha","nao abre","tela branca","nao salva","nao carrega","nao foi possivel","invalid","negado"))
 trechos=[l for l in linhas if sum(c.isalpha() for c in l)>=4][:6]
 return {"linhas":linhas,"texto":texto,"tela":tela,"orientacao":orientacao,"erro":erro,"trechos":trechos}
def _prefixo_anexo(nome,tipo,b64,ocr=""):
 fmt={"image/jpeg":"JPG","image/png":"PNG","image/webp":"WebP"}.get(tipo,"imagem")
 kb=max(1,round(len(b64)*3/4/1024))
 a=_analise_print(ocr)
 if a["trechos"]:
  citados="; ".join("“"+x+"”" for x in a["trechos"][:5])
  tela=f" Você está em {a['tela']}." if a["tela"] else ""
  return (f"👀 Li seu print ({fmt}, {kb} KB). Na imagem aparece: {citados}.{tela} ")
 return (f"📷 Recebi seu print ({fmt}, {kb} KB), mas não consegui ler texto nele "
  "(foto sem texto, borrada ou leitura indisponível neste aparelho), então não vou fingir que li. "
  "O print ficou guardado nesta conversa para o administrador Renilson ver. Pelo seu texto: ")
@app.get("/api/minha-ideia")
def chat_list(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return {"items":[{"sender":c.sender,"texto":c.texto,"criada_em":c.created_at.isoformat(),"anexo":{"nome":c.anexo_nome,"tipo":c.anexo_tipo,"conteudo_base64":c.anexo_b64,"ocr_texto":getattr(c,"ocr_text","") or ""} if getattr(c,"anexo_b64","") else None} for c in s.query(Chat).filter_by(user_id=p["uid"]).order_by(Chat.id).all()],
  "ideias":[{"id":i.id,"texto":i.texto,"status":i.status,"criada_em":i.created_at.isoformat()} for i in s.query(Idea).filter_by(user_id=p["uid"]).order_by(Idea.id.desc()).all()]}
@app.post("/api/minha-ideia",status_code=201)
def chat_send(b:IdeaIn,authorization:str|None=Header(None)):
 p=auth(authorization);nome,tipo,b64=_anexo_ideia(b);texto=b.texto.strip()
 if len(texto)<3 and not b64:raise HTTPException(400,"Escreva, fale ou anexe uma foto/print.")
 ocr=(b.anexo_ocr or "").strip()[:12000] if b64 else ""
 analise=_analise_print(ocr) if b64 else None
 cor=None
 if b64 and len(texto)<3:
  # só o print: o Rafael responde pelo que leu na imagem
  if analise["erro"]:
   resp=(_prefixo_anexo(nome,tipo,b64,ocr)+"🔧 Pelo texto do print isso é erro/bug: reparo automático, "
    "sem autorização do administrador. Já registrei em reparo e o Renilson é avisado; quando concluir, você é avisado aqui.")
   status="reparo"
  elif analise["tela"]:
   resp=(_prefixo_anexo(nome,tipo,b64,ocr)+analise["orientacao"]+
    " Se travar em algum botão dessa tela, me diga qual que eu resolvo com você.")
   status="duvida"
  elif analise["trechos"]:
   resp=(_prefixo_anexo(nome,tipo,b64,ocr)+
    "Me diga o que você quer fazer nessa tela (ou o que deu errado) que eu respondo pelo que está no print. "
    "O administrador Renilson também pode ver a imagem.")
   status="duvida"
  else:
   resp=(_prefixo_anexo(nome,tipo,b64,ocr)+
    "me conte em qual tela você está e o que aconteceu (erro, dúvida ou ideia). "
    "Registrei como pendente para o administrador Renilson ver a imagem e decidir; "
    "se for erro/bug, é reparo automático sem autorização.")
   status="pendente"
  texto_chat="📷 Foto/print anexado (sem texto)."
 else:
  resp,status,cor=rafael(texto)
  texto_chat=texto
  if b64:
   if analise["erro"] and status in ("duvida","pendente"):
    resp=(_prefixo_anexo(nome,tipo,b64,ocr)+"🔧 Pelo texto do print isso é erro/bug: reparo automático, "
     "sem autorização do administrador. Já registrei em reparo e o Renilson é avisado; quando concluir, você é avisado aqui.")
    status="reparo"
   else:
    resp=_prefixo_anexo(nome,tipo,b64,ocr)+resp
    if analise["orientacao"] and status=="duvida":resp+=" "+analise["orientacao"]
    if analise["erro"] and status not in ("feito","reparo"):
     resp+=" No print também aparece sinal de erro: se travou, me confirme que deixo em reparo automático sem autorização."
 with Session() as s:
  ideia=Idea(user_id=p["uid"],tenant_id=tenant(p),texto=texto or ("[print anexado: "+nome+"]"),status=status);s.add(ideia)
  s.add(Chat(user_id=p["uid"],sender="cliente",texto=texto_chat,anexo_nome=nome,anexo_tipo=tipo,anexo_b64=b64,ocr_text=ocr));s.add(Chat(user_id=p["uid"],sender="rafael",texto=resp))
  if cor:
   u=s.query(User).filter_by(id=p["uid"]).first();u.theme=cor
  s.commit();return {"resposta":resp,"status":status,"theme":cor,"tipo":status,
   "anexo":{"nome":nome,"tipo":tipo,"ocr_texto":ocr} if b64 else None}
@app.get("/api-admin/ideias")
def admin_ideias(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só o administrador.")
 with Session() as s:return {"items":[{"id":i.id,"texto":i.texto,"status":i.status} for i in s.query(Idea).order_by(Idea.id.desc()).all()]}

# ---- Etapa 2 ----
from fastapi.responses import PlainTextResponse
import csv,io
from datetime import date
class PrazoIn(BaseModel):inicio:str;dias:int=15;uteis:bool=True;feriados:list[str]=[]
class PermIn(BaseModel):user_id:int;permissoes:dict
@app.get("/site")
def site():return FileResponse(BASE/"static/index.html")
@app.get("/api/dashboard2")
def dashboard2(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);hoje=date.today().isoformat()
 with Session() as s:
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid).all()]
  by=lambda m:[x for x in rows if x["module"]==m]
  proc,fin,ag=by("processos"),by("financeiro"),by("agenda")
  areas={}
  for x in proc:areas[x.get("area") or "Sem área"]=areas.get(x.get("area") or "Sem área",0)+1
  return {"processos_ativos":len([x for x in proc if x.get("status") not in ("encerrado","arquivado")]),"encerrados":len([x for x in proc if x.get("status") in ("encerrado","arquivado")]),"clientes":len(by("clientes")),"atendimentos":len(by("atendimentos")),"publicacoes":len(by("publicacoes")),"movimentacoes":len(by("movimentacoes")),"areas":areas,
  "prazos_vencidos":[x for x in ag if x.get("tipo")=="prazo" and str(x.get("data",""))<hoje and x.get("status")!="concluído"],"prazos_proximos":sorted([x for x in ag if x.get("tipo")=="prazo" and str(x.get("data",""))>=hoje],key=lambda x:x.get("data",""))[:8],
  "audiencias":sorted([x for x in ag if x.get("tipo")=="audiência" and str(x.get("data",""))>=hoje],key=lambda x:x.get("data",""))[:8],"compromissos_hoje":[x for x in ag if x.get("data")==hoje],
  "recebido":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="receber" and x.get("status")=="pago"),"receber":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="receber" and x.get("status")!="pago"),"pagar":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="pagar" and x.get("status")!="pago"),
  "inadimplentes":[x for x in fin if x.get("tipo")=="receber" and x.get("status")!="pago" and str(x.get("vencimento",""))<hoje]}
@app.get("/api/busca")
def busca(q:str="",authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tenant(p)).all()]
  return {"items":[x for x in rows if q.lower() in json.dumps(x,ensure_ascii=False).lower()][:50]}
@app.post("/api/calculadora-prazo")
def calc_prazo(b:PrazoIn,authorization:str|None=Header(None)):
 auth(authorization)
 try:d=date.fromisoformat(b.inicio)
 except Exception:raise HTTPException(400,"Data inicial inválida (AAAA-MM-DD).")
 feriados=set(b.feriados);restam=b.dias;memoria=[]
 while restam>0:
  d+=timedelta(days=1)
  if b.uteis and (d.weekday()>=5 or d.isoformat() in feriados):memoria.append(f"{d.isoformat()} pulado (fim de semana/feriado)");continue
  restam-=1;memoria.append(f"{d.isoformat()} contou, faltam {restam}")
 return {"vencimento":d.isoformat(),"memoria":memoria,"aviso":"Confira e aprove manualmente: feriados locais e suspensões devem ser informados/conferidos pelo advogado."}
@app.get("/api/relatorio.csv")
def relatorio(authorization:str|None=Header(None)):
 p=auth(authorization);out=io.StringIO();w=csv.writer(out,delimiter=";");w.writerow(["modulo","dados"])
 with Session() as s:
  for r in s.query(Record).filter_by(tenant_id=tenant(p)).all():w.writerow([r.module,r.data])
 return PlainTextResponse(out.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=advocacia-pro-relatorio.csv"})
@app.put("/api/permissoes")
def permissoes(b:PermIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"] not in ("Administrador","Sócio","Cliente"):raise HTTPException(403,"Sem permissão.")
 with Session() as s:
  u=s.query(User).filter_by(id=b.user_id).first()
  if not u or (p["role"]!="Administrador" and u.tenant_id!=p["tenant_id"]):raise HTTPException(404,"Usuário não encontrado")
  u.permissions=json.dumps(b.permissoes,ensure_ascii=False);s.commit();return {"ok":True}

# ---- Etapa 3.0 ----
from fastapi.responses import Response
class CalcIn(BaseModel):
 tipo:str;valor:float=0;taxa:float=0;meses:float=0;salario:float=0;anos:float=0;percentual:float=0;pena_anos:float=0;cumprido_meses:float=0;dias:float=0;indice:float=0;horas:float=0
class AnexoIn(BaseModel):processo_id:int=0;processo:str="";cliente:str="";cliente_id:int=0;descricao:str="";nome:str;tipo:str="application/octet-stream";conteudo_b64:str
@app.get("/api/dashboard3")
def dashboard3(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);hoje=date.today();amanha=(hoje+timedelta(days=1)).isoformat();semana=(hoje+timedelta(days=7)).isoformat();h=hoje.isoformat()
 with Session() as s:
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid).all()];by=lambda m:[x for x in rows if x["module"]==m]
  proc,fin,ag=by("processos"),by("financeiro"),by("agenda");areas={}
  for x in proc:areas[x.get("area") or "Sem área"]=areas.get(x.get("area") or "Sem área",0)+1
  prazos=[x for x in ag if x.get("tipo")=="prazo"]
  return {"versao":VERSAO,"processos_ativos":len([x for x in proc if x.get("status") not in ("encerrado","arquivado")]),"encerrados":len([x for x in proc if x.get("status") in ("encerrado","arquivado")]),
  "clientes":len(by("clientes")),"documentos":len(by("documentos"))+len(by("modelos")),"anexos":len(by("anexos")),"atendimentos":len(by("atendimentos")),"publicacoes":len(by("publicacoes")),"movimentacoes":len(by("movimentacoes")),
  "tarefas_pendentes":[x for x in by("tarefas") if x.get("status")!="concluída"],"areas":areas,
  "prazos_vencidos":[x for x in prazos if str(x.get("data",""))<h and x.get("status")!="concluído"],
  "prazos_24h":[x for x in prazos if h<=str(x.get("data",""))<=amanha and x.get("status")!="concluído"],
  "prazos_proximos":sorted([x for x in prazos if str(x.get("data",""))>=h],key=lambda x:x.get("data",""))[:8],
  "audiencias_semana":sorted([x for x in ag if x.get("tipo")=="audiência" and h<=str(x.get("data",""))<=semana],key=lambda x:x.get("data","")),
  "compromissos_hoje":[x for x in ag if x.get("data")==h],
  "recebido":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="receber" and x.get("status")=="pago"),
  "receber":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="receber" and x.get("status")!="pago"),
  "pagar":sum(float(x.get("valor") or 0) for x in fin if x.get("tipo")=="pagar" and x.get("status")!="pago"),
  "inadimplentes":[x for x in fin if x.get("tipo")=="receber" and x.get("status")!="pago" and str(x.get("vencimento",""))<h]}
@app.get("/api/processos/{pid}")
def processo_detalhe(pid:int,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Record).filter_by(id=pid,tenant_id=tid,module="processos").first()
  if not r:raise HTTPException(404,"Processo não encontrado")
  proc=rec(r);rows=[rec(x) for x in s.query(Record).filter_by(tenant_id=tid).all()]
  def ligado(x):
   return str(x.get("processo_id") or "")==str(pid) or (proc.get("numero_cnj") and x.get("processo")==proc["numero_cnj"]) or (x.get("processo") and str(pid)==str(x.get("processo")))
  rel={m:[x for x in rows if x["module"]==m and ligado(x)] for m in ("movimentacoes","publicacoes","documentos","agenda","financeiro","tarefas")}
  anexos=[{k:v for k,v in x.items() if k!="conteudo_b64"} for x in rows if x["module"]=="anexos" and ligado(x)]
  timeline=[]
  for m in ("movimentacoes","publicacoes","agenda"):
   for x in rel[m]:timeline.append({"data":x.get("data") or x.get("vencimento") or "","tipo":m,"titulo":x.get("titulo") or x.get("resumo") or x.get("descricao") or m,"detalhe":x.get("descricao") or x.get("resumo") or ""})
  if proc.get("data_distribuicao"):timeline.append({"data":proc["data_distribuicao"],"tipo":"distribuição","titulo":"Distribuição do processo","detalhe":proc.get("tribunal","")})
  timeline.sort(key=lambda x:str(x["data"]))
  return {"processo":proc,**rel,"anexos":anexos,"timeline":timeline}
EXT_ANEXO=r"\.(pdf|png|jpe?g|webp|gif|docx?|odt|rtf|xlsx?|ods|csv|txt|zip|mp3|mp4)$"
@app.get("/api/anexos")
def anexo_listar(processo_id:int=0,processo:str="",authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tenant(p),module="anexos").order_by(Record.id.desc()).all()]
  if processo_id:rows=[x for x in rows if str(x.get("processo_id") or "")==str(processo_id)]
  elif processo:rows=[x for x in rows if x.get("processo")==processo]
  return {"items":[{k:v for k,v in x.items() if k!="conteudo_b64"} for x in rows]}
@app.post("/api/anexos",status_code=201)
def anexo_criar(b:AnexoIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 try:raw=base64.b64decode(b.conteudo_b64,validate=True)
 except Exception:raise HTTPException(400,"Arquivo inválido.")
 if len(raw)>10*1024*1024:raise HTTPException(400,"Arquivo maior que 10 MB.")
 if not re.search(EXT_ANEXO,b.nome.lower()):raise HTTPException(400,"Envie Word, PDF, imagem, Excel, texto, áudio, vídeo ou ZIP.")
 if b.nome.lower().endswith(".pdf") and not raw.startswith(b"%PDF"):raise HTTPException(400,"O arquivo não é um PDF válido.")
 if re.search(r"\.(docx|xlsx|odt|ods|zip)$",b.nome.lower()) and not raw.startswith(b"PK"):raise HTTPException(400,"Arquivo Office/ZIP inválido.")
 d={"processo_id":b.processo_id,"processo":b.processo,"cliente":b.cliente,"cliente_id":b.cliente_id,"descricao":b.descricao,
    "nome":b.nome,"tipo":b.tipo,"tamanho":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"conteudo_b64":b.conteudo_b64}
 with Session() as s:
  r=Record(tenant_id=tenant(p),module="anexos",data=json.dumps(d,ensure_ascii=False));s.add(r);audit(s,p,"anexar arquivo",b.nome);s.commit()
  return {"id":r.id,"nome":b.nome,"tamanho":len(raw),"sha256":d["sha256"]}
@app.get("/api/anexos/{aid}/baixar")
def anexo_baixar(aid:int,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=s.query(Record).filter_by(id=aid,tenant_id=tenant(p),module="anexos").first()
  if not r:raise HTTPException(404,"Anexo não encontrado")
  d=json.loads(r.data);raw=base64.b64decode(d["conteudo_b64"])
  return Response(raw,media_type=d.get("tipo") or "application/octet-stream",headers={"Content-Disposition":f'attachment; filename="{d.get("nome","anexo")}"'})

# ---- Editor de peça + IA Rafael (4.16) ----
import html as _html,io as _io,zipfile as _zip
class PecaIn(BaseModel):
 processo_id:int=0;processo:str="";cliente:str="";cliente_id:int=0;titulo:str="Peça jurídica";tipo:str="Petição";texto:str="";html:str=""
class RafaelIn(BaseModel):
 pergunta:str="";tipo_peca:str="Petição";processo_id:int=0;processo:str="";cliente:str="";fatos:str="";texto_atual:str="";acao:str="ajudar"
def _texto_limpo(t):
 t=re.sub(r"<br\s*/?>","\n",t or "",flags=re.I);t=re.sub(r"</(p|div|h[1-6]|li)>","\n",t,flags=re.I)
 t=re.sub(r"<[^>]+>","",t);return _html.unescape(t).strip()
def _peca_dict(r):
 d=rec(r);d["palavras"]=len((d.get("texto") or "").split());return d
@app.get("/api/pecas")
def pecas_listar(processo_id:int=0,processo:str="",authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  rows=[_peca_dict(r) for r in s.query(Record).filter_by(tenant_id=tenant(p),module="pecas").order_by(Record.id.desc()).all()]
  if processo_id:rows=[x for x in rows if str(x.get("processo_id") or "")==str(processo_id)]
  elif processo:rows=[x for x in rows if x.get("processo")==processo]
  return {"items":rows}
@app.post("/api/pecas",status_code=201)
def peca_criar(b:PecaIn,authorization:str|None=Header(None)):
 p=auth(authorization);texto=b.texto.strip() or _texto_limpo(b.html)
 if not texto:raise HTTPException(400,"Escreva a peça no editor antes de salvar.")
 d={"processo_id":b.processo_id,"processo":b.processo,"cliente":b.cliente,"cliente_id":b.cliente_id,
    "titulo":b.titulo.strip() or "Peça jurídica","tipo":b.tipo,"texto":texto,"html":b.html,"status":"rascunho",
    "atualizada_em":now().isoformat()}
 with Session() as s:
  r=Record(tenant_id=tenant(p),module="pecas",data=json.dumps(d,ensure_ascii=False));s.add(r);audit(s,p,"salvar peça",d["titulo"]);s.commit()
  return _peca_dict(r)
@app.put("/api/pecas/{pid}")
def peca_editar(pid:int,b:PecaIn,authorization:str|None=Header(None)):
 p=auth(authorization);texto=b.texto.strip() or _texto_limpo(b.html)
 if not texto:raise HTTPException(400,"Escreva a peça no editor antes de salvar.")
 with Session() as s:
  r=s.query(Record).filter_by(id=pid,tenant_id=tenant(p),module="pecas").first()
  if not r:raise HTTPException(404,"Peça não encontrada")
  d=json.loads(r.data);d.update({"titulo":b.titulo.strip() or d.get("titulo","Peça jurídica"),"tipo":b.tipo,
   "texto":texto,"html":b.html,"processo_id":b.processo_id or d.get("processo_id",0),
   "processo":b.processo or d.get("processo",""),"cliente":b.cliente or d.get("cliente",""),
   "atualizada_em":now().isoformat()});r.data=json.dumps(d,ensure_ascii=False);audit(s,p,"editar peça",d["titulo"]);s.commit()
  return _peca_dict(r)
@app.get("/api/pecas/{pid}/exportar")
def peca_exportar(pid:int,formato:str="docx",authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=s.query(Record).filter_by(id=pid,tenant_id=tenant(p),module="pecas").first()
  if not r:raise HTTPException(404,"Peça não encontrada")
  d=json.loads(r.data)
 titulo=d.get("titulo","peca");nome=re.sub(r"[^A-Za-z0-9_-]+","-",titulo).strip("-") or "peca"
 texto=d.get("texto","")
 if formato=="txt":
  return Response(texto,media_type="text/plain; charset=utf-8",headers={"Content-Disposition":f'attachment; filename="{nome}.txt"'})
 if formato!="docx":raise HTTPException(400,"Formato: docx ou txt. Para PDF, use Imprimir/PDF na tela.")
 paras="".join(f"<w:p><w:pPr><w:jc w:val=\"both\"/></w:pPr><w:r><w:t xml:space=\"preserve\">{_html.escape(l)}</w:t></w:r></w:p>" if l.strip() else "<w:p/>" for l in texto.split("\n"))
 doc=('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
  '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+paras+
  '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1417" w:right="1417" w:bottom="1417" w:left="1701"/></w:sectPr></w:body></w:document>')
 ct=('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
  '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
  '<Default Extension="xml" ContentType="application/xml"/>'
  '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
 rels=('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
  '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
 buf=_io.BytesIO()
 with _zip.ZipFile(buf,"w",_zip.ZIP_DEFLATED) as z:
  z.writestr("[Content_Types].xml",ct);z.writestr("_rels/.rels",rels);z.writestr("word/document.xml",doc)
 return Response(buf.getvalue(),media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  headers={"Content-Disposition":f'attachment; filename="{nome}.docx"'})
def _rafael_local(b,proc):
 tipo=(b.tipo_peca or "Petição").strip();perg=(b.pergunta or "").strip();fatos=(b.fatos or "").strip()
 cliente=b.cliente or proc.get("cliente","") or "[cliente]";cnj=b.processo or proc.get("numero_cnj","") or "[número CNJ]"
 adv=proc.get("advogado_responsavel","") or "[advogado responsável, OAB]"
 estrutura={
  "habeas corpus":["I — DA PRISÃO E DA URGÊNCIA (data, autoridade coatora, fundamento da prisão)","II — DA AUSÊNCIA DOS REQUISITOS DA PRISÃO PREVENTIVA (art. 312 do CPP: materialidade, indícios e perigo concreto)","III — DAS MEDIDAS CAUTELARES DIVERSAS (art. 319 do CPP)","IV — DO PEDIDO LIMINAR e, no mérito, da concessão da ordem"],
  "contestação":["I — PRELIMINARES (se houver: incompetência, ilegitimidade, prescrição)","II — DOS FATOS (versão do réu, com datas e documentos)","III — DO MÉRITO (rebater ponto a ponto a inicial)","IV — DAS PROVAS que pretende produzir","V — DOS PEDIDOS (improcedência, custas e honorários)"],
  "recurso":["I — DA TEMPESTIVIDADE e do cabimento","II — DA DECISÃO RECORRIDA (resumo fiel)","III — DAS RAZÕES (erro de fato/direito, ponto a ponto)","IV — DO PEDIDO DE REFORMA/ANULAÇÃO e do efeito suspensivo, se cabível"],
  "defesa":["I — DOS FATOS (cronologia com datas)","II — DA TESE DEFENSIVA principal e das subsidiárias","III — DAS PROVAS e testemunhas","IV — DOS PEDIDOS"],
 }.get(tipo.lower(),["I — DOS FATOS (cronologia, datas, documentos)","II — DO DIREITO (fundamento legal conferido em fonte oficial)","III — DAS PROVAS","IV — DOS PEDIDOS (claros e numerados)"])
 linhas=[f"Olá! Sou o Rafael. Vou ajudar você a montar a peça: {tipo}.",""]
 if perg:linhas+=["Sobre o que você perguntou:",perg,""]
 linhas+=["Estrutura sugerida para esta peça:"]
 linhas+=[f"  {i}. {x}" for i,x in enumerate(estrutura,1)]
 linhas+=["","Minuta inicial (complete os colchetes com os dados reais):","",
  f"EXCELENTÍSSIMO(A) SENHOR(A) JUIZ(A) DE DIREITO — {proc.get('vara','[vara]')}, {proc.get('comarca','[comarca]')}",
  "",f"Processo nº {cnj}",f"Cliente: {cliente} · Advogado: {adv}","",
  f"{tipo.upper()}","",
  "DOS FATOS",fatos or "[Descreva os fatos em ordem cronológica: o que aconteceu, quando, quem participou e quais documentos provam.]","",
  "DO DIREITO","[Insira aqui a fundamentação legal conferida em fonte oficial. Eu não invento lei nem jurisprudência — confira antes de protocolar.]","",
  "DOS PEDIDOS","a) [pedido principal];","b) [pedidos subsidiários];","c) a produção das provas indicadas.","",
  "Nestes termos, pede deferimento.","[Cidade], [data].",adv,"",
  "Próximos passos: 1) complete os fatos com datas; 2) anexe os documentos (Word/PDF) aqui no processo; "
  "3) peça-me para revisar um trecho colando o texto; 4) revise tudo antes de protocolar — a responsabilidade é do advogado."]
 return "\n".join(linhas)
@app.post("/api/ia/rafael")
def ia_rafael(b:RafaelIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);proc={}
 with Session() as s:
  if b.processo_id:
   r=s.query(Record).filter_by(id=b.processo_id,tenant_id=tid,module="processos").first()
   if r:proc=rec(r)
  integ=s.query(Integration).filter_by(tenant_id=tid,name="IA externa (OpenAI/compatível)").first()
  cred=integ.credentials_enc if integ else "";ident=integ.identifier if integ else ""
 if cred:
  try:
   chave=FERNET.decrypt(cred.encode()).decode();cfg={}
   try:cfg=json.loads(chave)
   except Exception:cfg={"api_key":chave}
   base=(cfg.get("base_url") or "https://api.openai.com/v1").rstrip("/");modelo=cfg.get("model") or ident or "gpt-4o-mini"
   prompt=(f"Você é Rafael, assistente jurídico do ADVOCACIA PRO. Ajude a montar a peça ({b.tipo_peca}) "
    f"do processo {b.processo or proc.get('numero_cnj','')} do cliente {b.cliente or proc.get('cliente','')}. "
    f"Pergunta do advogado: {b.pergunta}\nFatos: {b.fatos}\nTexto atual:\n{b.texto_atual[:6000]}\n"
    "Responda em português, com estrutura e minuta. Nunca invente jurisprudência, número de processo ou lei; "
    "marque [conferir] onde precisar de fonte oficial. Exija revisão do advogado.")
   req=urllib.request.Request(base+"/chat/completions",data=json.dumps({"model":modelo,
    "messages":[{"role":"system","content":"Assistente jurídico. Não invente jurisprudência."},
                {"role":"user","content":prompt}]}).encode(),
    headers={"Content-Type":"application/json","Authorization":"Bearer "+cfg.get("api_key","")})
   with urllib.request.urlopen(req,timeout=45) as resp:dados=json.loads(resp.read())
   texto=dados["choices"][0]["message"]["content"]
   return {"resposta":texto,"fonte":"IA externa configurada pelo escritório","aviso":"Revise e confira fontes oficiais antes de protocolar. Sigilo: o texto foi enviado ao provedor configurado."}
  except Exception as e:
   return {"resposta":_rafael_local(b,proc),"fonte":"Rafael local (a IA externa falhou: "+str(e)[:120]+")",
           "aviso":"Rascunho local sem jurisprudência inventada. Revise antes de usar."}
 return {"resposta":_rafael_local(b,proc),"fonte":"Rafael local — sem IA externa configurada",
         "aviso":"Para IA externa real, cadastre a chave em Configurações → IA externa (OpenAI/compatível). Nada de jurisprudência inventada; revise antes de protocolar."}
@app.post("/api/atendimentos/{aid}/converter",status_code=201)
def converter(aid:int,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Record).filter_by(id=aid,tenant_id=tid,module="atendimentos").first()
  if not r:raise HTTPException(404,"Atendimento não encontrado")
  d=json.loads(r.data);nome=d.get("nome","")
  if not nome:raise HTTPException(400,"Atendimento sem nome.")
  cli=Record(tenant_id=tid,module="clientes",data=json.dumps({"nome":nome,"whatsapp":d.get("whatsapp",""),"origem":d.get("origem",""),"portal_token":secrets.token_urlsafe(18)},ensure_ascii=False))
  s.add(cli);d["etapa"]="Cliente ativo";r.data=json.dumps(d,ensure_ascii=False);s.commit();return rec(cli)
@app.post("/api/calculadora")
def calculadora(b:CalcIn,authorization:str|None=Header(None)):
 auth(authorization);mem=[];res=0
 if min(b.valor,b.taxa,b.meses,b.salario,b.anos,b.percentual,b.pena_anos,b.cumprido_meses,b.dias,b.horas)<0:raise HTTPException(400,"Valores não podem ser negativos.")
 if b.tipo=="juros_simples":
  juros=b.valor*(b.taxa/100)*b.meses;res=b.valor+juros;mem=[f"Juros simples: {b.valor:.2f} × {b.taxa}% × {b.meses} meses = {juros:.2f}",f"Total: {res:.2f}"]
 elif b.tipo=="juros_compostos":
  res=b.valor*((1+b.taxa/100)**b.meses);mem=[f"Juros compostos: {b.valor:.2f} × (1+{b.taxa/100})^{b.meses} = {res:.2f}"]
 elif b.tipo=="honorarios":
  res=b.valor*b.percentual/100;mem=[f"{b.valor:.2f} × {b.percentual}% = {res:.2f}"]
 elif b.tipo=="fgts":
  res=b.salario*0.08*b.meses;mem=[f"FGTS estimado: salário {b.salario:.2f} × 8% × {b.meses} meses = {res:.2f} (sem multa/juros; conferir extrato oficial)"]
 elif b.tipo=="ferias":
  res=b.salario+b.salario/3;mem=[f"Férias + 1/3: {b.salario:.2f} + {b.salario/3:.2f} = {res:.2f}"]
 elif b.tipo=="decimo_terceiro":
  res=b.salario*b.meses/12;mem=[f"13º proporcional: {b.salario:.2f} × {b.meses}/12 = {res:.2f}"]
 elif b.tipo=="pensao":
  res=b.salario*b.percentual/100;mem=[f"Pensão estimada: {b.salario:.2f} × {b.percentual}% = {res:.2f}"]
 elif b.tipo=="tempo_contribuicao":
  res=b.anos*12+b.meses;mem=[f"Tempo: {b.anos} anos e {b.meses} meses = {res:.0f} meses (conferir CNIS)"]
 elif b.tipo=="detracao":
  total=b.pena_anos*12;restante=max(total-b.cumprido_meses,0);res=restante;mem=[f"Pena total {total:.0f} meses − cumprido/detraído {b.cumprido_meses:.0f} = restante {restante:.0f} meses"]
 elif b.tipo=="progressao":
  total=b.pena_anos*12;res=total*b.percentual/100;mem=[f"Estimativa: {total:.0f} meses × {b.percentual}% = {res:.1f} meses para o marco informado (regra depende do crime/data; revisão obrigatória)"]
 elif b.tipo=="atualizacao":
  res=b.valor*(1+b.indice/100);mem=[f"Atualização pelo índice informado: {b.valor:.2f} × (1+{b.indice}%) = {res:.2f} (use índice oficial do período e confira a fonte)"]
 elif b.tipo=="multa":
  res=b.valor*b.percentual/100;mem=[f"Multa: {b.valor:.2f} × {b.percentual}% = {res:.2f}"]
 elif b.tipo=="horas_extras":
  vh=b.salario/220;res=vh*(1+b.percentual/100)*b.horas;mem=[f"Hora normal estimada: {b.salario:.2f}/220 = {vh:.2f}",f"Horas extras: {vh:.2f} × (1+{b.percentual}%) × {b.horas}h = {res:.2f} (conferir jornada/divisor aplicável)"]
 elif b.tipo=="rescisao":
  saldo=b.salario*b.dias/30;ferias=b.salario+b.salario/3;decimo=b.salario*b.meses/12;fgts=b.salario*0.08*b.meses;multa_fgts=fgts*0.4
  res=saldo+ferias+decimo+multa_fgts;mem=[f"Saldo de salário ({b.dias} dias): {saldo:.2f}",f"Férias + 1/3: {ferias:.2f}",f"13º proporcional ({b.meses} meses): {decimo:.2f}",f"Multa FGTS estimada 40% sobre {fgts:.2f}: {multa_fgts:.2f}","Estimativa sem aviso prévio, descontos e verbas específicas — conferir TRCT e extrato FGTS."]
 elif b.tipo=="remicao":
  res=b.dias//3;mem=[f"Remição por trabalho: {b.dias:.0f} dias ÷ 3 = {res:.0f} dias remidos (conferir atestado e decisão judicial)"]
 elif b.tipo=="prescricao":
  res=b.anos;mem=[f"Prazo informado: {b.anos} anos. A prescrição depende da pretensão, marcos interruptivos/suspensivos e regra aplicável — estimativa para conferência do advogado."]
 elif b.tipo=="beneficio":
  res=b.valor*b.percentual/100;mem=[f"Benefício estimado: média {b.valor:.2f} × {b.percentual}% = {res:.2f} (conferir CNIS, regra de transição e coeficiente oficial)"]
 else:raise HTTPException(400,"Calculadora inválida")
 return {"resultado":round(res,2),"memoria":mem,"aviso":"Memória de cálculo para conferência do advogado; índices/regras oficiais devem ser conferidos na fonte."}
@app.get("/api/relatorio/{tipo}")
def relatorio_tipo(tipo:str,authorization:str|None=Header(None)):
 p=auth(authorization)
 if tipo not in MODULES:raise HTTPException(404,"Relatório inválido")
 with Session() as s:
  items=[rec(r) for r in s.query(Record).filter_by(tenant_id=tenant(p),module=tipo).all()]
  for x in items:x.pop("portal_token",None);x.pop("conteudo_b64",None)
  total=sum(float(x.get("valor") or 0) for x in items)
  return {"tipo":tipo,"emitido_em":now().isoformat(),"total_registros":len(items),"total_valor":total,"items":items}
@app.get("/api/seguranca")
def seguranca(authorization:str|None=Header(None)):
 p=auth(authorization)
 return {"versao":VERSAO,"admin_password_configurada":bool(os.environ.get("ADMIN_PASSWORD")),"secret_configurada":bool(os.environ.get("SECRET_KEY")),
 "mfa_disponivel":True,"backup_exportavel":True,"auditoria":True,"orientacao":"Produção: defina ADMIN_PASSWORD forte e SECRET_KEY própria no Render, torne o repositório privado, ative MFA e troque qualquer senha padrão. Nunca envie senhas pelo chat."}

# ---- Força-tarefa 3.1: MFA, backup, auditoria, comercial ----
import struct
def totp_ok(secret_b32,code):
 try:
  key=base64.b32decode(secret_b32.upper()+"="*(-len(secret_b32)%8))
  for janela in (-1,0,1):
   msg=struct.pack(">Q",int(time.time())//30+janela)
   h=hmac.new(key,msg,hashlib.sha1).digest();o=h[-1]&15
   val=(struct.unpack(">I",h[o:o+4])[0]&0x7fffffff)%1000000
   if hmac.compare_digest(f"{val:06d}",str(code).strip()):return True
 except Exception:return False
 return False
class MfaIn(BaseModel):code:str=""
@app.post("/api/mfa/configurar")
def mfa_configurar(authorization:str|None=Header(None)):
 p=auth(authorization);secret=base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")
 with Session() as s:
  u=s.query(User).filter_by(id=p["uid"]).first();u.mfa_secret_enc=FERNET.encrypt(secret.encode()).decode();u.mfa_enabled=0;s.commit()
 return {"secret":secret,"otpauth":f"otpauth://totp/ADVOCACIA%20PRO:{p['sub']}?secret={secret}&issuer=ADVOCACIA%20PRO",
 "aviso":"Cadastre no aplicativo autenticador e confirme com o código. Guarde a chave em local seguro; nunca envie pelo chat."}
@app.post("/api/mfa/confirmar")
def mfa_confirmar(b:MfaIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(id=p["uid"]).first()
  if not u.mfa_secret_enc:raise HTTPException(400,"Configure o MFA primeiro.")
  if not totp_ok(FERNET.decrypt(u.mfa_secret_enc.encode()).decode(),b.code):raise HTTPException(400,"Código incorreto.")
  u.mfa_enabled=1;audit(s,p,"mfa ativar");s.commit();return {"ok":True,"mfa":True}
@app.post("/api/mfa/desativar")
def mfa_desativar(b:MfaIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  u=s.query(User).filter_by(id=p["uid"]).first()
  if u.mfa_enabled and not totp_ok(FERNET.decrypt(u.mfa_secret_enc.encode()).decode(),b.code):raise HTTPException(400,"Código incorreto.")
  u.mfa_enabled=0;u.mfa_secret_enc="";audit(s,p,"mfa desativar");s.commit();return {"ok":True,"mfa":False}
@app.get("/api/backup")
def backup(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]=="Estagiário" or (p["role"]=="Cliente" and p.get("tenant_id")!=p.get("uid")):raise HTTPException(403,"Backup é do responsável pelo escritório.")
 tid=tenant(p)
 with Session() as s:
  dados={"sistema":"ADVOCACIA PRO","versao":VERSAO,"exportado_em":now().isoformat(),"tenant_id":tid,
   "registros":[{"module":r.module,"data":json.loads(r.data)} for r in s.query(Record).filter_by(tenant_id=tid).all()]}
  audit(s,p,"backup exportar",len(dados["registros"]));s.commit()
 return Response(json.dumps(dados,ensure_ascii=False,indent=1),media_type="application/json",
  headers={"Content-Disposition":"attachment; filename=advocacia-pro-backup.json"})
class BackupIn(BaseModel):registros:list[dict]=[]
@app.post("/api/backup/restaurar")
def backup_restaurar(b:BackupIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]=="Estagiário" or (p["role"]=="Cliente" and p.get("tenant_id")!=p.get("uid")):raise HTTPException(403,"Restauração é do responsável pelo escritório.")
 tid=tenant(p);n=0
 with Session() as s:
  existentes={(r.module,r.data) for r in s.query(Record).filter_by(tenant_id=tid).all()}
  for item in b.registros[:5000]:
   module=item.get("module");data=item.get("data") or {}
   if module not in MODULES or not isinstance(data,dict):continue
   data={k:v for k,v in data.items() if k not in ("id","module")}
   raw=json.dumps(data,ensure_ascii=False)
   if (module,raw) in existentes:continue
   s.add(Record(tenant_id=tid,module=module,data=raw));existentes.add((module,raw));n+=1
  audit(s,p,"backup restaurar",n);s.commit()
 return {"ok":True,"importados":n,"aviso":"Restauração sem duplicar registros idênticos. Confira os módulos."}
@app.get("/api/auditoria")
def auditoria(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]=="Estagiário" or (p["role"]=="Cliente" and p.get("tenant_id")!=p.get("uid")):raise HTTPException(403,"Auditoria é do responsável.")
 with Session() as s:
  q=s.query(Audit) if p["role"]=="Administrador" else s.query(Audit).filter_by(tenant_id=tenant(p))
  return {"items":[{"acao":a.acao,"detalhe":a.detalhe,"criada_em":a.created_at.isoformat() if a.created_at else ""} for a in q.order_by(Audit.id.desc()).limit(200).all()]}
@app.get("/api-admin/assinantes")
def admin_assinantes(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só o administrador IDEIA.")
 with Session() as s:
  return {"items":[{"id":u.id,"nome":u.name,"email":u.email,"empresa":u.company,"papel":u.role,"ativo":bool(u.active),
   "demo_ate":u.trial_expires_at.isoformat() if u.trial_expires_at else None,"mfa":bool(getattr(u,"mfa_enabled",0)),"whatsapp":u.whatsapp or "","cep":getattr(u,"cep","") or "","cidade":getattr(u,"cidade","") or "","uf":getattr(u,"uf","") or ""}
   for u in s.query(User).order_by(User.id).all()]}
class AssinanteIn(BaseModel):ativo:bool|None=None;dias:int=0
@app.patch("/api-admin/assinantes/{uid}")
def admin_assinante(uid:int,b:AssinanteIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"]!="Administrador":raise HTTPException(403,"Só o administrador IDEIA.")
 with Session() as s:
  u=s.query(User).filter_by(id=uid).first()
  if not u:raise HTTPException(404,"Assinante não encontrado")
  if b.ativo is not None and u.username!="admin":u.active=1 if b.ativo else 0
  if b.dias:u.trial_expires_at=max(_aware(u.trial_expires_at),now())+timedelta(days=b.dias) if u.trial_expires_at else now()+timedelta(days=b.dias)
  audit(s,p,"assinante atualizar",uid);s.commit();return {"ok":True,"ativo":bool(u.active)}

# ---- 4.0 cliente central, modelos, execução ----
MODELOS={
"contrato_honorarios":("Contrato de honorários advocatícios","CONTRATO DE HONORÁRIOS ADVOCATÍCIOS\n\nContratante: {nome}, documento {documento}, endereço {endereco}.\nContratado: escritório/advogado responsável.\nObjeto: prestação de serviços jurídicos. Honorários e forma de pagamento: [completar].\n\n[Revisão obrigatória do advogado responsável antes da assinatura.]"),
"procuracao_ad_judicia":("Procuração ad judicia","PROCURAÇÃO AD JUDICIA\n\nOutorgante: {nome}, documento {documento}, endereço {endereco}.\nOutorgado: [advogado, OAB]. Poderes: representar em juízo, nos termos da lei.\n\n[Revisão obrigatória do advogado responsável.]"),
"procuracao_extrajudicial":("Procuração extrajudicial","PROCURAÇÃO EXTRAJUDICIAL\n\nOutorgante: {nome}, documento {documento}. Poderes específicos: [completar].\n\n[Revisão obrigatória do advogado responsável.]"),
"hipossuficiencia":("Declaração de hipossuficiência","DECLARAÇÃO DE HIPOSSUFICIÊNCIA\n\nEu, {nome}, documento {documento}, declaro não possuir condições de arcar com custas sem prejuízo do sustento, nos termos da lei.\n\n[Revisão obrigatória do advogado responsável.]"),
"termo_ciencia":("Termo de ciência","TERMO DE CIÊNCIA\n\nCliente: {nome}, documento {documento}. Declaro ciência de: [completar].\n\n[Revisão obrigatória do advogado responsável.]"),
"termo_acordo":("Termo de acordo","TERMO DE ACORDO\n\nPartes: {nome} e [outra parte]. Condições: [completar].\n\n[Revisão obrigatória do advogado responsável.]"),
"recibo_honorarios":("Recibo de honorários","RECIBO DE HONORÁRIOS\n\nRecebido de {nome}, documento {documento}, o valor de R$ [valor], referente a honorários advocatícios.\n\n[Revisão obrigatória do advogado responsável.]"),
"distrato":("Distrato contratual","DISTRATO CONTRATUAL\n\nPartes: {nome} e escritório. Rescindem o contrato de [data], nas condições: [completar].\n\n[Revisão obrigatória do advogado responsável.]"),
"renuncia_mandato":("Renúncia de mandato","RENÚNCIA DE MANDATO\n\nCliente: {nome}, documento {documento}. Comunica-se a renúncia, observadas as formalidades legais.\n\n[Revisão obrigatória do advogado responsável.]"),
"notificacao_extrajudicial":("Notificação extrajudicial","NOTIFICAÇÃO EXTRAJUDICIAL\n\nNotificante: {nome}, documento {documento}. Notificado: [completar]. Fatos e pedido: [completar].\n\n[Revisão obrigatória do advogado responsável.]"),
"peticao":("Petição (modelo)","PETIÇÃO\n\nAutor: {nome}, documento {documento}, endereço {endereco}.\nFatos: [completar]. Fundamentação conferida em fontes oficiais: [inserir]. Pedido: [completar].\n\n[Revisão obrigatória do advogado responsável; sem jurisprudência inventada.]"),
}
@app.get("/api/modelos-biblioteca")
def modelos_biblioteca(authorization:str|None=Header(None)):
 auth(authorization);return {"items":[{"id":k,"titulo":v[0]} for k,v in MODELOS.items()]}
class ModeloIn(BaseModel):modelo:str;cliente_id:int=0
@app.post("/api/modelos-biblioteca/preencher")
def modelo_preencher(b:ModeloIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 if b.modelo not in MODELOS:raise HTTPException(404,"Modelo não encontrado")
 dados={"nome":"[nome]","documento":"[CPF/CNPJ]","endereco":"[endereço]"}
 if b.cliente_id:
  with Session() as s:
   r=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tenant(p),module="clientes").first()
   if not r:raise HTTPException(404,"Cliente não encontrado")
   c=json.loads(r.data);dados={"nome":c.get("nome") or dados["nome"],"documento":c.get("documento") or dados["documento"],"endereco":c.get("endereco") or dados["endereco"]}
 titulo,texto=MODELOS[b.modelo]
 return {"titulo":titulo,"texto":texto.format(**dados),"aviso":"Modelo para revisão do advogado responsável antes de assinar/usar."}

# ---- Contratação de defesa criminal: contrato de honorários + procuração ----
class DefesaIn(BaseModel):
 cliente_id:int;advogado_id:int=0;processo:str="";tribunal:str="";comarca:str="";vara:str=""
 classe:str="Ação Penal";crime:str="";fase:str="";situacao:str="";atuacao:str=""
 guia:str="";pena_total:str="";regime:str="";detracao_meses:str="";remicao_dias:str=""
 pena_restante:str="";progressao_estimativa:str="";pedidos:str="";status:str="contratado"
 honorarios:str="";entrada:str="";parcelas:str="";vencimento:str="";forma_pagamento:str=""
 cidade:str="";substabelecer:str="com reserva de poderes";observacao:str=""
def _fmt_brl(v):
 try:
  n=float(v) if isinstance(v,(int,float)) else float(str(v).replace(".","").replace(",","."))
  return "R$ "+f"{n:,.2f}".replace(",","X").replace(".",",").replace("X",".")
 except Exception:return str(v or "[valor]")
@app.post("/api/defesa-criminal/contratar",status_code=201)
def defesa_contratar(b:DefesaIn,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"execucao_penal",True);tid=tenant(p)
 with Session() as s:
  rc=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tid,module="clientes").first()
  if not rc:raise HTTPException(404,"Cliente não encontrado. Pesquise com a lupa e selecione o cliente cadastrado.")
  cli=json.loads(rc.data)
  adv={}
  if b.advogado_id:
   ra=s.query(Record).filter_by(id=b.advogado_id,tenant_id=tid,module="advogados").first()
   if not ra:raise HTTPException(404,"Advogado não encontrado. Cadastre em Advogados / OAB.")
   adv=json.loads(ra.data)
  nome=cli.get("nome") or "[cliente]";doc=cli.get("documento") or "[CPF]"
  qual_cli=f"{nome}, {cli.get('tipo') or 'pessoa física'}, documento {doc}"
  if cli.get("rg"):qual_cli+=f", RG {cli['rg']}"
  if cli.get("estado_civil"):qual_cli+=f", {cli['estado_civil']}"
  if cli.get("profissao"):qual_cli+=f", {cli['profissao']}"
  if cli.get("endereco"):qual_cli+=f", residente e domiciliado(a) em {cli['endereco']}"
  adv_nome=adv.get("nome") or "[advogado responsável]"
  oab=(adv.get("oab") or "").strip();sec=(adv.get("seccional") or "").strip()
  qual_adv=adv_nome+(f", inscrito(a) na OAB/{sec} sob o nº {oab}" if oab else ", OAB [número/seccional]")
  if adv.get("escritorio"):qual_adv+=f", com escritório em {adv['escritorio']}"
  acao=b.classe or "Ação Penal"
  if b.processo:acao+=f" nº {b.processo}"
  local_acao=" — ".join(x for x in [b.vara,b.comarca,b.tribunal] if x)
  if local_acao:acao+=f", em trâmite perante {local_acao}"
  atuacao=b.atuacao or "defesa técnica integral, acompanhamento de audiências e interrogatório, pedidos de liberdade, habeas corpus quando cabível, alegações finais, recursos e execução penal"
  hoje=(now()-timedelta(hours=3)).strftime("%d/%m/%Y")
  cidade=b.cidade or b.comarca or "[cidade]"
  pag=f"honorários de {_fmt_brl(b.honorarios)}"
  if b.entrada:pag+=f", sendo {_fmt_brl(b.entrada)} de entrada"
  if b.parcelas:pag+=f" e o restante em {b.parcelas} parcela(s)"
  if b.vencimento:pag+=f", com vencimento em {b.vencimento}"
  if b.forma_pagamento:pag+=f", via {b.forma_pagamento}"
  contrato=f"""CONTRATO DE HONORÁRIOS ADVOCATÍCIOS — DEFESA CRIMINAL

CONTRATANTE: {qual_cli}.
CONTRATADO(A): {qual_adv}.

CLÁUSULA 1ª — OBJETO. O(a) CONTRATADO(A) prestará defesa técnica ao(à) CONTRATANTE na {acao}{f", imputação: {b.crime}" if b.crime else ""}{f", fase atual: {b.fase}" if b.fase else ""}{f", situação do cliente: {b.situacao}" if b.situacao else ""}.

CLÁUSULA 2ª — ATUAÇÃO DO ADVOGADO. A atuação compreende: {atuacao}. Não se promete resultado, absolvição ou prazo de decisão judicial.

CLÁUSULA 3ª — HONORÁRIOS. Pelos serviços, o(a) CONTRATANTE pagará {pag}. Custas, despesas processuais, deslocamentos e honorários de terceiros não estão incluídos, salvo ajuste escrito em contrário.

CLÁUSULA 4ª — OBRIGAÇÕES. O(a) CONTRATANTE fornecerá documentos e informações verdadeiras e comparecerá aos atos para os quais for intimado(a). O(a) CONTRATADO(A) atuará com zelo, sigilo profissional e informará o andamento relevante.

CLÁUSULA 5ª — RESCISÃO E FORO. A rescisão observará o trabalho já realizado e as formalidades legais da renúncia/substituição de mandato. Fica eleito o foro de {cidade} para as questões deste contrato, ressalvadas as regras legais de competência.

E, por estarem de acordo, assinam as partes em 2 (duas) vias.

{cidade}, {hoje}.

________________________________________
{nome} — CONTRATANTE (CPF/CNPJ {doc})

________________________________________
{adv_nome} — CONTRATADO(A){f" (OAB/{sec} {oab})" if oab else ""}

Testemunha 1: ____________________________  CPF: ________________
Testemunha 2: ____________________________  CPF: ________________

[Revisão obrigatória do advogado responsável antes da assinatura.]"""
  procuracao=f"""PROCURAÇÃO AD JUDICIA ET EXTRA — DEFESA CRIMINAL

OUTORGANTE: {qual_cli}.
OUTORGADO(A): {qual_adv}.

Pelo presente instrumento, o(a) OUTORGANTE nomeia e constitui seu(sua) bastante procurador(a) o(a) OUTORGADO(A), a quem confere os poderes da cláusula ad judicia et extra para representá-lo(a) na {acao}{f", imputação: {b.crime}" if b.crime else ""}, podendo propor, contestar e acompanhar ações e incidentes, apresentar defesa preliminar/resposta à acusação, acompanhar inquérito policial, audiência de custódia e interrogatório, requerer liberdade provisória, revogação ou substituição de prisão preventiva, impetrar habeas corpus, produzir provas, arrolar testemunhas, apresentar alegações finais, interpor recursos e contrarrazões, atuar na execução penal (progressão, remição, detração, livramento e demais incidentes), transigir quando autorizado, receber intimações, substabelecer {b.substabelecer or "com reserva de poderes"}, e praticar todos os atos necessários à defesa, nos termos da lei.

{cidade}, {hoje}.

________________________________________
{nome}
CPF/CNPJ {doc} — OUTORGANTE

[Revisão obrigatória do advogado responsável antes da assinatura e do protocolo.]"""
  base={"cliente":nome,"cliente_id":b.cliente_id,"advogado":adv_nome,"advogado_id":b.advogado_id,
   "processo":b.processo,"tribunal":b.tribunal,"comarca":b.comarca,"vara":b.vara,"classe":b.classe,
   "crime":b.crime,"fase":b.fase,"situacao":b.situacao,"atuacao":atuacao,"guia":b.guia,
   "pena_total":b.pena_total,"regime":b.regime,"detracao_meses":b.detracao_meses,
   "remicao_dias":b.remicao_dias,"pena_restante":b.pena_restante,
   "progressao_estimativa":b.progressao_estimativa,"pedidos":b.pedidos,"status":b.status or "contratado",
   "honorarios":b.honorarios,"observacao":b.observacao}
  rex=Record(tenant_id=tid,module="execucao_penal",data=json.dumps(base,ensure_ascii=False));s.add(rex);s.flush()
  rcon=Record(tenant_id=tid,module="contratos",data=json.dumps(
   {"cliente":nome,"cliente_id":b.cliente_id,"titulo":f"Contrato de honorários — defesa criminal {b.processo}".strip(),
    "valor":b.honorarios,"status":"assinatura pendente","conteudo":contrato},ensure_ascii=False));s.add(rcon);s.flush()
  rpro=Record(tenant_id=tid,module="documentos",data=json.dumps(
   {"titulo":f"Procuração — defesa criminal {b.processo}".strip(),"cliente":nome,"cliente_id":b.cliente_id,
    "processo":b.processo,"tipo":"procuração","conteudo":procuracao},ensure_ascii=False));s.add(rpro);s.flush()
  audit(s,p,"defesa criminal contratar",f"{nome} {b.processo}");s.commit()
  return {"ok":True,"execucao_id":rex.id,"contrato_id":rcon.id,"procuracao_id":rpro.id,"cliente_id":b.cliente_id,
   "cliente":nome,"advogado":adv_nome,"contrato":contrato,"procuracao":procuracao,
   "aviso":"Contrato e procuração salvos na ficha do cliente. Revisão e assinatura do advogado responsável antes de protocolar."}

class HonorariosIn(BaseModel):
 cliente_id:int;advogado_id:int=0;tipo_acao:str="Criminal";processo:str="";descricao:str=""
 valor:str="";abrangencia:str="Somente 1ª instância";forma_pagamento:str="Pix"
 entrada:str="";parcelas:str="";vencimento:str="";cidade:str="";assinatura:str="digital";observacao:str=""
def _num_brl(v):
 try:return float(str(v or "0").replace("R$","").strip().replace(".","").replace(",","."))
 except Exception:return 0.0
@app.post("/api/financeiro/honorarios/acordo",status_code=201)
def honorarios_acordo(b:HonorariosIn,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"financeiro",True);tid=tenant(p)
 valor=_num_brl(b.valor);entrada=_num_brl(b.entrada)
 if valor<=0:raise HTTPException(400,"Informe o valor do acordo de honorários.")
 if entrada<0 or entrada>valor:raise HTTPException(400,"A entrada não pode ser maior que o valor do acordo.")
 with Session() as s:
  rc=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tid,module="clientes").first()
  if not rc:raise HTTPException(404,"Cliente não encontrado. Pesquise por CPF ou nome e selecione o cliente cadastrado.")
  cli=json.loads(rc.data);adv={}
  if b.advogado_id:
   ra=s.query(Record).filter_by(id=b.advogado_id,tenant_id=tid,module="advogados").first()
   if not ra:raise HTTPException(404,"Advogado não encontrado. Cadastre em Advogados / OAB.")
   adv=json.loads(ra.data)
  nome=cli.get("nome") or "[cliente]";doc=cli.get("documento") or "[CPF/CNPJ]"
  qual_cli=f"{nome}, {cli.get('tipo') or 'pessoa física'}, documento {doc}"
  if cli.get("endereco"):qual_cli+=f", residente e domiciliado(a) em {cli['endereco']}"
  adv_nome=adv.get("nome") or "[advogado responsável]";oab=(adv.get("oab") or "").strip();sec=(adv.get("seccional") or "").strip()
  qual_adv=adv_nome+(f", inscrito(a) na OAB/{sec} sob o nº {oab}" if oab else ", OAB [número/seccional]")
  hoje=(now()-timedelta(hours=3)).strftime("%d/%m/%Y");cidade=b.cidade or "[cidade]"
  forma=(b.forma_pagamento or "Pix").strip()
  if forma.lower().startswith("integral"):pag=f"pagamento integral de {_fmt_brl(valor)}"
  elif entrada>0:pag=f"entrada de {_fmt_brl(entrada)} e o restante de {_fmt_brl(valor-entrada)}"+(f" em {b.parcelas} parcela(s)" if b.parcelas else "")
  else:pag=f"{_fmt_brl(valor)}"+(f" em {b.parcelas} parcela(s)" if b.parcelas else "")
  pag+=f", via {forma}"
  if b.vencimento:pag+=f", com vencimento em {b.vencimento}"
  objeto=f"ação {b.tipo_acao or 'jurídica'}"+(f" nº {b.processo}" if b.processo else "")+(f" — {b.descricao}" if b.descricao else "")
  abrang=b.abrangencia or "Somente 1ª instância"
  documento=f"""ACORDO DE HONORÁRIOS ADVOCATÍCIOS

CONTRATANTE: {qual_cli}.
CONTRATADO(A): {qual_adv}.

CLÁUSULA 1ª — OBJETO. O(a) CONTRATADO(A) prestará serviços jurídicos ao(à) CONTRATANTE na {objeto}.

CLÁUSULA 2ª — ABRANGÊNCIA. Este acordo vale para: {abrang}. Atos fora dessa abrangência dependem de novo ajuste escrito entre as partes. Não se promete resultado nem prazo de decisão judicial.

CLÁUSULA 3ª — VALOR E PAGAMENTO. Pelos serviços, o(a) CONTRATANTE pagará honorários totais de {_fmt_brl(valor)}, na forma: {pag}. Custas, despesas processuais e honorários de terceiros não estão incluídos, salvo ajuste escrito em contrário.

CLÁUSULA 4ª — COMPROMISSO. O(a) CONTRATANTE declara que leu, entendeu e concorda com este acordo, comprometendo-se a pagar nas datas ajustadas e a fornecer documentos e informações verdadeiras. O(a) CONTRATADO(A) atuará com zelo e sigilo profissional.

CLÁUSULA 5ª — ASSINATURA. Este documento pode ser assinado manualmente (impresso) ou digitalmente pelo link/QR Code IDEIA CERT enviado ao celular do(a) CONTRATANTE, com validação dos dados e registro de auditoria. Fica eleito o foro de {cidade}, ressalvadas as regras legais de competência.

{cidade}, {hoje}.

________________________________________
{nome} — CONTRATANTE (CPF/CNPJ {doc})

________________________________________
{adv_nome} — CONTRATADO(A){f" (OAB/{sec} {oab})" if oab else ""}

Testemunha 1: ____________________________  CPF: ________________
Testemunha 2: ____________________________  CPF: ________________

[Revisão obrigatória do advogado responsável antes da assinatura.]"""
  compromisso=f"""TERMO DE COMPROMISSO DE PAGAMENTO — HONORÁRIOS

Eu, {qual_cli}, comprometo-me a pagar ao(à) advogado(a) {qual_adv} os honorários de {_fmt_brl(valor)} referentes à {objeto}, abrangência: {abrang}, na forma: {pag}.

Declaro que li e concordo com o acordo de honorários e que assinarei manualmente ou digitalmente pelo link/QR Code IDEIA CERT.

{cidade}, {hoje}.

________________________________________
{nome} (CPF/CNPJ {doc})

[Revisão obrigatória do advogado responsável antes da assinatura.]"""
  fin={"descricao":f"Honorários — {b.tipo_acao} {b.processo}".strip(),"cliente":nome,"cliente_id":b.cliente_id,
   "advogado":adv_nome,"advogado_id":b.advogado_id,"tipo":"receber","categoria":"honorários",
   "tipo_acao":b.tipo_acao,"processo":b.processo,"abrangencia":abrang,"forma_pagamento":forma,
   "valor":valor,"entrada":entrada,"parcelas":b.parcelas,"vencimento":b.vencimento,
   "assinatura":b.assinatura or "digital","status":"assinatura pendente","observacao":b.observacao}
  rfin=Record(tenant_id=tid,module="financeiro",data=json.dumps(fin,ensure_ascii=False));s.add(rfin);s.flush()
  rcon=Record(tenant_id=tid,module="contratos",data=json.dumps(
   {"cliente":nome,"cliente_id":b.cliente_id,"advogado":adv_nome,"titulo":f"Acordo de honorários — {b.tipo_acao} {b.processo}".strip(),
    "valor":valor,"status":"assinatura pendente","conteudo":documento},ensure_ascii=False));s.add(rcon);s.flush()
  rdoc=Record(tenant_id=tid,module="documentos",data=json.dumps(
   {"titulo":f"Termo de compromisso — honorários {b.processo}".strip(),"cliente":nome,"cliente_id":b.cliente_id,
    "advogado":adv_nome,"processo":b.processo,"tipo":"termo de compromisso","status":"assinatura pendente","conteudo":compromisso},ensure_ascii=False));s.add(rdoc);s.flush()
  audit(s,p,"financeiro acordo honorarios",f"{nome} {b.tipo_acao} {valor}");s.commit()
  return {"ok":True,"financeiro_id":rfin.id,"contrato_id":rcon.id,"compromisso_id":rdoc.id,"procuracao_id":rdoc.id,
   "cliente_id":b.cliente_id,"cliente":nome,"cliente_whatsapp":cli.get("whatsapp") or cli.get("telefone") or "",
   "advogado":adv_nome,"valor":valor,"documento":documento,"contrato":documento,"compromisso":compromisso,"procuracao":compromisso,
   "aviso":"Acordo salvo no financeiro e na ficha do cliente. Assinatura manual: imprima e assine. Digital: gere o link/QR IDEIA CERT para o cliente assinar pelo celular."}

# ---- WhatsApp: KILL-SWITCH de segurança (28/12/2026) ----
# Envio automático/QR/automações DESLIGADOS por padrão. Só religa com
# WHATSAPP_AUTOMATIC_ENABLED=1 no ambiente E conexão oficial aprovada.
# Fila/histórico guardados; link manual wa.me segue livre.
WHATSAPP_AVISO_SEGURANCA=("WhatsApp desconectado por segurança — somente "
 "conexão oficial; use o link manual (wa.me).")
def _wa_automatico_habilitado():
 return os.environ.get("WHATSAPP_AUTOMATIC_ENABLED","").strip().lower() in ("1","true","sim","yes")
WA_AUTOMACOES={"audiencia_vespera":"Audiência amanhã — aviso ao cliente","prazo_defesa":"Prazo de defesa vencendo","publicacao_nova":"Nova publicação/intimação do processo","honorarios":"Honorários — acordo/vencimento","assinatura":"Link de assinatura IDEIA CERT","manual":"Mensagem manual do escritório"}
def _wa_config():
 url=os.environ.get("WHATSAPP_CONNECTOR_URL","").strip().rstrip("/")
 return url,os.environ.get("WHATSAPP_CONNECTOR_KEY","").strip()
def _wa_instalado():
 u,k=_wa_config();return bool(_wa_automatico_habilitado() and u and k)
def _wa_sessao(tid):return f"advocacia-{tid}"
def _wa_req(method,path,body=None,timeout=20):
 url,key=_wa_config()
 if not _wa_automatico_habilitado():raise HTTPException(503,WHATSAPP_AVISO_SEGURANCA+" Nada foi enviado.")
 if not url or not key:raise HTTPException(503,"Conector de WhatsApp ainda não instalado neste servidor. As mensagens ficam na fila.")
 req=urllib.request.Request(url+path,data=json.dumps(body or {}).encode() if method!="GET" else None,method=method,
  headers={"Content-Type":"application/json","x-connector-key":key})
 try:
  with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read().decode() or "{}")
 except urllib.error.HTTPError as e:
  try:pl=json.loads(e.read().decode() or "{}")
  except Exception:pl={}
  raise HTTPException(e.code if 400<=e.code<600 else 502,str(pl.get("error") or pl.get("detail") or "O conector de WhatsApp recusou a operação. Confira a conexão ou envie pelo WhatsApp Web."))
 except Exception:
  raise HTTPException(502,"Não consegui falar com o conector de WhatsApp agora — ele pode estar dormindo no plano grátis ou a sessão caiu. Aguarde e tente de novo, ou envie pelo WhatsApp Web.")
def _wa_status(tid):
 if not _wa_automatico_habilitado():
  return {"connector_installed":False,"connected":False,"connecting":False,"phone":"","qr":"",
   "automatico_habilitado":False,"status_label":WHATSAPP_AVISO_SEGURANCA,
   "error":WHATSAPP_AVISO_SEGURANCA}
 if not _wa_instalado():
  return {"connector_installed":False,"connected":False,"connecting":False,"phone":"","qr":"",
   "automatico_habilitado":True,
   "status_label":"Conector de WhatsApp ainda não instalado — mensagens ficam na fila e podem sair pelo WhatsApp Web.",
   "error":"Falta ligar o conector (WHATSAPP_CONNECTOR_URL/KEY) neste servidor."}
 try:d=_wa_req("GET",f"/sessions/{_wa_sessao(tid)}/status",timeout=10)
 except HTTPException as e:
  return {"connector_installed":True,"connected":False,"connecting":False,"phone":"","qr":"",
   "status_label":"Sem conexão com o conector de WhatsApp.","error":e.detail}
 conn=bool(d.get("connected"));qr=str(d.get("qr") or "")
 return {"connector_installed":True,"connected":conn,"connecting":bool(d.get("connecting")),
  "phone":str(d.get("phone") or ""),"qr":qr,"qr_expires_at":d.get("qr_expires_at"),
  "status_label":(f"WhatsApp conectado ✅ {d.get('phone') or ''}".strip() if conn else
   "Aguardando leitura do QR Code…" if qr else "WhatsApp não conectado. Gere o QR Code e escaneie com o celular do escritório."),
  "error":str(d.get("last_error") or "")}
def _wa_automacoes(s,tid):
 r=s.query(Record).filter_by(tenant_id=tid,module="whatsapp_config").first()
 saved={}
 if r:
  try:saved=json.loads(r.data).get("automacoes") or {}
  except Exception:saved={}
 if not _wa_automatico_habilitado():return {k:False for k in WA_AUTOMACOES}
 return {k:bool(saved.get(k,True)) for k in WA_AUTOMACOES}
def _wa_fila(s,tid):
 out=[]
 for r in s.query(Record).filter_by(tenant_id=tid,module="whatsapp").order_by(Record.id.desc()).limit(50).all():
  d=json.loads(r.data);d["id"]=r.id
  tel=re.sub(r"\D","",str(d.get("telefone") or ""))
  if tel and not tel.startswith("55"):tel="55"+tel
  d["link_whatsapp_web"]=f"https://wa.me/{tel}?text="+urllib.parse.quote(str(d.get("mensagem") or "")) if tel else ""
  out.append(d)
 return out
def _wa_enfileirar(s,tid,cliente,cliente_id,telefone,mensagem,tipo="manual"):
 tel=re.sub(r"\D","",str(telefone or ""))
 if tel.startswith("55") and len(tel) in (12,13):tel=tel[2:]
 d={"cliente":cliente or "","cliente_id":cliente_id or 0,"telefone":tel,"mensagem":mensagem,"tipo":tipo,
  "status":"na fila" if len(tel) in (10,11) else "número inválido","tentativas":0,"criado_em":now().isoformat(),"erro":"" if len(tel) in (10,11) else "Cliente sem WhatsApp válido (com DDD)."}
 r=Record(tenant_id=tid,module="whatsapp",data=json.dumps(d,ensure_ascii=False));s.add(r);s.flush();d["id"]=r.id;return d
def _wa_tentar(s,tid,r):
 d=json.loads(r.data)
 if d.get("status") in ("enviada","cancelada","número inválido"):return d
 if not _wa_instalado():
  d["status"]="aguardando conector";d["erro"]=(WHATSAPP_AVISO_SEGURANCA+" Mensagem guardada na fila.") if not _wa_automatico_habilitado() else "Conector não instalado — mensagem na fila; envie pelo WhatsApp Web se for urgente."
  r.data=json.dumps(d,ensure_ascii=False);return d
 tel=re.sub(r"\D","",str(d.get("telefone") or ""))
 if tel and not tel.startswith("55"):tel="55"+tel
 d["tentativas"]=int(d.get("tentativas") or 0)+1
 try:
  _wa_req("POST",f"/sessions/{_wa_sessao(tid)}/send",{"to":tel,"text":d.get("mensagem") or ""},timeout=30)
  d["status"]="enviada";d["erro"]="";d["enviado_em"]=now().isoformat()
 except HTTPException as e:
  d["status"]="erro ao enviar";d["erro"]=e.detail
 r.data=json.dumps(d,ensure_ascii=False);return d
class WhatsAppEnviarIn(BaseModel):cliente_id:int=0;cliente:str="";telefone:str="";mensagem:str;tipo:str="manual"
class WhatsAppAutomacoesIn(BaseModel):automacoes:dict
@app.get("/api/whatsapp/status")
def whatsapp_status(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  fila=_wa_fila(s,tid)
  return {**_wa_status(tid),"sessao":_wa_sessao(tid),"automacoes":_wa_automacoes(s,tid),
   "rotulos_automacoes":WA_AUTOMACOES,"fila":fila,
   "na_fila":len([x for x in fila if x.get("status") in ("na fila","aguardando conector","erro ao enviar")]),
   "aviso":WHATSAPP_AVISO_SEGURANCA+" As mensagens ficam guardadas na fila/histórico e o botão do link manual (wa.me) abre a conversa com o texto pronto."}
@app.post("/api/whatsapp/conectar")
def whatsapp_conectar(authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"whatsapp",True);tid=tenant(p)
 _wa_req("POST",f"/sessions/{_wa_sessao(tid)}/qr",{},timeout=30)
 with Session() as s:audit(s,p,"whatsapp gerar qr",_wa_sessao(tid));s.commit()
 return _wa_status(tid)
@app.post("/api/whatsapp/desconectar")
def whatsapp_desconectar(authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"whatsapp",True);tid=tenant(p)
 _wa_req("POST",f"/sessions/{_wa_sessao(tid)}/disconnect",{},timeout=30)
 with Session() as s:audit(s,p,"whatsapp desconectar",_wa_sessao(tid));s.commit()
 return _wa_status(tid)
@app.post("/api/whatsapp/enviar",status_code=201)
def whatsapp_enviar(b:WhatsAppEnviarIn,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"whatsapp",True);tid=tenant(p)
 if not b.mensagem.strip():raise HTTPException(400,"Escreva a mensagem.")
 with Session() as s:
  nome,telefone=b.cliente,b.telefone
  if b.cliente_id:
   rc=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tid,module="clientes").first()
   if not rc:raise HTTPException(404,"Cliente não encontrado.")
   cli=json.loads(rc.data);nome=nome or cli.get("nome") or "";telefone=telefone or cli.get("whatsapp") or cli.get("telefone") or ""
  auto=_wa_automacoes(s,tid)
  if b.tipo in WA_AUTOMACOES and b.tipo!="manual" and not auto.get(b.tipo,True):
   raise HTTPException(400,"Automação desligada para este tipo de aviso. Ligue em WhatsApp → Automações.")
  d=_wa_enfileirar(s,tid,nome,b.cliente_id,telefone,b.mensagem.strip(),b.tipo or "manual")
  r=s.query(Record).filter_by(id=d["id"]).first();d=_wa_tentar(s,tid,r);d["id"]=r.id
  audit(s,p,"whatsapp enviar",f"{nome} {d.get('status')}");s.commit()
  tel=re.sub(r"\D","",str(d.get("telefone") or ""))
  if tel and not tel.startswith("55"):tel="55"+tel
  d["link_whatsapp_web"]=f"https://wa.me/{tel}?text="+urllib.parse.quote(str(d.get("mensagem") or "")) if tel else ""
  return d
@app.post("/api/whatsapp/processar-fila")
def whatsapp_processar(authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"whatsapp",True);tid=tenant(p)
 with Session() as s:
  itens=s.query(Record).filter_by(tenant_id=tid,module="whatsapp").order_by(Record.id).limit(50).all()
  out=[]
  for r in itens:
   d=json.loads(r.data)
   if d.get("status") in ("na fila","aguardando conector","erro ao enviar"):
    out.append(_wa_tentar(s,tid,r))
  audit(s,p,"whatsapp processar fila",str(len(out)));s.commit()
  return {"ok":True,"processadas":len(out),"enviadas":len([x for x in out if x.get("status")=="enviada"]),
   "status":_wa_status(tid),"fila":_wa_fila(s,tid)}
@app.put("/api/whatsapp/automacoes")
def whatsapp_automacoes_salvar(b:WhatsAppAutomacoesIn,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"whatsapp",True);tid=tenant(p)
 with Session() as s:
  auto={k:(bool((b.automacoes or {}).get(k,True)) if _wa_automatico_habilitado() else False) for k in WA_AUTOMACOES}
  r=s.query(Record).filter_by(tenant_id=tid,module="whatsapp_config").first()
  if not r:r=Record(tenant_id=tid,module="whatsapp_config",data="{}");s.add(r)
  r.data=json.dumps({"automacoes":auto},ensure_ascii=False)
  audit(s,p,"whatsapp automacoes",json.dumps(auto));s.commit()
  return {"ok":True,"automacoes":auto,"rotulos_automacoes":WA_AUTOMACOES}


class AdvogadoIn(BaseModel):
 nome:str;cpf:str="";oab:str="";seccional:str="";especialidades:str="";escritorio:str=""
 telefone:str="";whatsapp:str="";email:str="";cep:str="";endereco:str="";cidade:str="";uf:str=""
 tribunais:str="";permissoes:str="";certificado_tipo:str="";certificado_titular:str=""
 certificado_emissora:str="";certificado_validade:str="";certificado_arquivo:str=""
 pje_tribunal:str="";pje_login:str="";pje_grau:str="";pje_url:str=""
 pje_certificado_tipo:str="";pje_certificado_validade:str="";pje_status_cadastro:str=""
 pje_senha:str="";pje_pfx:str="";certificado_senha:str=""
 token_api:str="";observacao:str=""
@app.post("/api/advogados/incluir",status_code=201)
def advogado_incluir(b:AdvogadoIn,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"advogados",True);tid=tenant(p)
 nome=b.nome.strip()
 if len(nome.split())<2:raise HTTPException(400,"Informe o nome completo do advogado.")
 whats=re.sub(r"\D","",b.whatsapp or b.telefone)
 if whats.startswith("55") and len(whats) in (12,13):whats=whats[2:]
 if whats and len(whats) not in (10,11):raise HTTPException(400,"WhatsApp com DDD: (99) 99999-9999.")
 whats_fmt=f"({whats[:2]}) {whats[2:-4]}-{whats[-4:]}" if len(whats) in (10,11) else ""
 oab=re.sub(r"\D","",b.oab);sec=b.seccional.strip().upper()
 if b.oab and not oab:raise HTTPException(400,"Número da OAB só com números.")
 if sec and not re.fullmatch(r"[A-Z]{2}",sec):raise HTTPException(400,"Seccional é a UF com 2 letras (ex.: MA).")
 if b.email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",b.email.strip()):raise HTTPException(400,"E-mail inválido.")
 cpf=re.sub(r"\D","",b.cpf)
 if cpf and len(cpf)!=11:raise HTTPException(400,"CPF com 11 números.")
 if b.pje_senha.strip() or b.pje_pfx.strip() or b.certificado_senha.strip():
  raise HTTPException(400,"Não cadastre senha nem arquivo PFX/P12 do PJe/certificado. Guarde somente tribunal, login, tipo A1/A3, validade e status.")
 pje_tribunal=b.pje_tribunal.strip().upper();pje_login=b.pje_login.strip();pje_grau=b.pje_grau.strip()
 pje_cert_tipo=b.pje_certificado_tipo.strip().upper();pje_validade=b.pje_certificado_validade.strip()
 pje_status_cadastro=b.pje_status_cadastro.strip();pje_url=b.pje_url.strip()
 pje_informado=bool(pje_tribunal or pje_login or pje_grau or pje_url or pje_cert_tipo or pje_validade or pje_status_cadastro)
 if pje_informado and (not pje_tribunal or not pje_login):
  raise HTTPException(400,"Para cadastrar o PJe, informe o tribunal e o login do advogado (sem a senha).")
 if pje_cert_tipo and pje_cert_tipo not in ("A1","A3"):
  raise HTTPException(400,"Certificado do PJe: escolha A1 ou A3.")
 if pje_grau and pje_grau not in ("1º grau","2º grau","1º e 2º graus"):
  raise HTTPException(400,"Grau do PJe: escolha 1º grau, 2º grau ou 1º e 2º graus.")
 if pje_url:
  _u=urllib.parse.urlparse(pje_url)
  if _u.scheme!="https" or not (_u.hostname or "").endswith(".jus.br"):
   raise HTTPException(400,"Endereço do PJe deve ser o endereço oficial do tribunal, começando com https e terminando em .jus.br.")
 pje_status="não cadastrado"
 if pje_informado:
  pje_status=pje_status_cadastro or "cadastrado — aguardando validação oficial"
  if pje_validade:
   try:
    from datetime import date as _pje_date
    _validade=_pje_date.fromisoformat(pje_validade);_dias=(_validade-_pje_date.today()).days
   except Exception:raise HTTPException(400,"Validade do certificado do PJe inválida.")
   if _dias<0:pje_status="⚠️ certificado do PJe vencido"
   elif _dias<=30:pje_status=f"⚠️ certificado do PJe vence em {_dias} dia(s)"
   elif pje_status_cadastro:pje_status=pje_status_cadastro
 tribunais=b.tribunais
 if pje_informado and "PJe" not in tribunais:
  tribunais=(tribunais+", PJe").strip(", ")
 with Session() as s:
  if oab and sec:
   for r in s.query(Record).filter_by(tenant_id=tid,module="advogados").all():
    d=json.loads(r.data)
    if re.sub(r"\D","",str(d.get("oab") or ""))==oab and str(d.get("seccional") or "").upper()==sec:
     raise HTTPException(409,"Advogado já cadastrado com esta OAB/seccional.")
  d={"nome":nome,"cpf":cpf,"oab":oab,"seccional":sec,"especialidades":b.especialidades,
   "escritorio":b.escritorio,"telefone":whats_fmt,"whatsapp":whats_fmt,"email":b.email.strip().lower(),
   "cep":b.cep,"endereco":b.endereco,"cidade":b.cidade,"uf":b.uf.strip().upper(),
   "tribunais":tribunais,"permissoes":b.permissoes,
   "certificado_tipo":b.certificado_tipo,"certificado_titular":b.certificado_titular,
   "certificado_emissora":b.certificado_emissora,"certificado_validade":b.certificado_validade,
   "certificado_arquivo":b.certificado_arquivo,
   "certificado_status":("metadados cadastrados — aguardando validação oficial" if (b.certificado_tipo or b.certificado_arquivo) else "não cadastrado"),
   "pje_tribunal":pje_tribunal,"pje_login":pje_login,"pje_grau":pje_grau,"pje_url":pje_url,
   "pje_certificado_tipo":pje_cert_tipo,"pje_certificado_validade":pje_validade,
   "pje_status_cadastro":pje_status_cadastro,"pje_status":pje_status,
   "token_salvo":bool(b.token_api.strip()),"observacao":b.observacao,
   "aviso_seguranca":"Token guardado cifrado no sistema e nunca exibido. PJe e certificado: só tribunal/login/tipo A1 ou A3/validade/status; nunca cadastre senha nem arquivo PFX/P12 — A1/A3 só em cofre/assinador autorizado e tribunais/CNJ só com credenciamento oficial."}
  if b.token_api.strip():d["token_enc"]=FERNET.encrypt(b.token_api.strip().encode()).decode()
  r=Record(tenant_id=tid,module="advogados",data=json.dumps(d,ensure_ascii=False));s.add(r);s.flush()
  if b.certificado_tipo or b.certificado_arquivo:
   s.add(Record(tenant_id=tid,module="certificados",data=json.dumps(
    {"advogado":nome,"advogado_id":r.id,"tipo":b.certificado_tipo,"titular":b.certificado_titular or nome,
     "emissora":b.certificado_emissora,"validade":b.certificado_validade,"arquivo":b.certificado_arquivo,
     "status":"metadados cadastrados — aguardando validação oficial"},ensure_ascii=False)))
  audit(s,p,"advogado incluir",f"{nome} OAB {oab}/{sec}");s.commit()
  out=rec(r);out["aviso"]=d["aviso_seguranca"];return out

@app.get("/api/clientes/{cid}/central")
def cliente_central(cid:int,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  r=s.query(Record).filter_by(id=cid,tenant_id=tid,module="clientes").first()
  if not r:raise HTTPException(404,"Cliente não encontrado")
  cli=rec(r);rows=[rec(x) for x in s.query(Record).filter_by(tenant_id=tid).all()]
  def ligado(x):
   return str(x.get("cliente_id") or "")==str(cid) or x.get("cliente")==cli.get("nome")
  procs=[x for x in rows if x["module"]=="processos" and ligado(x)]
  cnjs={x.get("numero_cnj") for x in procs};pids={str(x["id"]) for x in procs}
  def do_proc(x):return str(x.get("processo_id") or "") in pids or x.get("processo") in cnjs
  rel={m:[x for x in rows if x["module"] in (m,) and (ligado(x) or do_proc(x))] for m in ("movimentacoes","publicacoes","documentos","contratos","financeiro","agenda","atendimentos","execucao_penal")}
  for v in rel.values():
   for x in v:x.pop("portal_token",None);x.pop("conteudo_b64",None)
  cli.pop("portal_token",None)
  return {"cliente":cli,"processos":procs,**rel,
   "resumo":{"processos_ativos":len([x for x in procs if x.get("status") not in ("encerrado","arquivado")]),
   "encerrados":len([x for x in procs if x.get("status") in ("encerrado","arquivado")]),
   "a_receber":sum(float(x.get("valor") or 0) for x in rel["financeiro"] if x.get("tipo")=="receber" and x.get("status")!="pago"),
   "proximos_compromissos":sorted([x for x in rel["agenda"] if str(x.get("data",""))>=date.today().isoformat()],key=lambda x:x.get("data",""))[:8]}}


# --- Consulta externa oficial: DJEN (nome da parte) + DataJud/CNJ (processo) + Receita (CNPJ) ---
# O DataJud NAO busca por CPF/CNPJ nem traz partes (Portaria CNJ 160/2020, LGPD) e nao tem indice do STF.
# Quem descobre processos pelo nome e o DJEN (Diario de Justica Eletronico Nacional, API publica do CNJ).
DATAJUD_KEY=os.environ.get("DATAJUD_API_KEY","TXpyMllLSUJIOW84aDU4bldtY2M6ZnQxaTN0WkxRcENaanQzWU9aRGw2dw==")
def _http_json(url,data=None,headers=None,timeout=12):
 req=urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,
  headers={"Accept":"application/json","User-Agent":"AdvocaciaPro-IDEIA/4.2",**(headers or {})},
  method="POST" if data is not None else "GET")
 with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read().decode("utf-8","replace"))
def _erro_fonte(e):
 if isinstance(e,urllib.error.HTTPError):return f"HTTP {e.code}"+(" (fonte bloqueou o servidor — tente de novo ou confira no portal oficial)" if e.code in (401,403,429) else "")
 return "sem resposta da fonte (timeout/rede)"
def _datajud_processo(sigla,numero):
 alias=re.sub(r"[^a-z0-9]","",(sigla or "").lower())
 if not alias or len(numero)!=20:return None
 d=_http_json(f"https://api-publica.datajud.cnj.jus.br/api_publica_{alias}/_search",
  {"size":1,"query":{"match":{"numeroProcesso":numero}}},
  {"Authorization":"APIKey "+DATAJUD_KEY,"Content-Type":"application/json"},timeout=10)
 hits=(d.get("hits") or {}).get("hits") or []
 if not hits:return {"encontrado_datajud":False}
 x=hits[0].get("_source") or {}
 movs=sorted(x.get("movimentos") or [],key=lambda m:str(m.get("dataHora","")),reverse=True)
 def _comp(m):
  out=[]
  for cp in (m.get("complementosTabelados") or []):
   if isinstance(cp,dict):
    t=": ".join(str(v) for v in (cp.get("descricao") or cp.get("nome"),cp.get("valor")) if v)
    if t:out.append(t)
  return out[:4]
 return {"encontrado_datajud":True,"classe_datajud":(x.get("classe") or {}).get("nome",""),
  "assuntos":[a.get("nome","") for a in (x.get("assuntos") or [])][:6],
  "orgao_julgador":(x.get("orgaoJulgador") or {}).get("nome",""),"grau":x.get("grau",""),
  "data_ajuizamento":x.get("dataAjuizamento",""),"ultima_atualizacao":x.get("dataHoraUltimaAtualizacao") or x.get("@timestamp",""),
  "tribunal_datajud":x.get("tribunal",""),"sistema":(x.get("sistema") or {}).get("nome","") if isinstance(x.get("sistema"),dict) else str(x.get("sistema") or ""),
  "formato":(x.get("formato") or {}).get("nome","") if isinstance(x.get("formato"),dict) else str(x.get("formato") or ""),
  "nivel_sigilo":x.get("nivelSigilo",0),"total_movimentos":len(movs),
  "movimentos":[{"nome":m.get("nome",""),"data":m.get("dataHora",""),"complementos":_comp(m)} for m in movs[:30]]}

def _nome_djen(it):
 """Nome da parte destinatária da publicação DJEN (nunca o advogado)."""
 cands=[]
 for chave in ("destinatarios","destinatário","partes","envolvidos"):
  v=it.get(chave)
  if isinstance(v,list):
   for d in v:
    if isinstance(d,dict):
     n=str(d.get("nome") or d.get("nomeParte") or d.get("nome_parte") or "").strip()
     if n:cands.append(n)
    elif isinstance(d,str) and d.strip():cands.append(d.strip())
 for chave in ("nomeParte","nome_parte","destinatario","parte"):
  v=it.get(chave)
  if isinstance(v,str) and v.strip():cands.append(v.strip())
 return cands
def _nome_bonito(n):
 peq={"de","da","do","das","dos","e"}
 return " ".join(w.lower() if w.lower() in peq and i else w.capitalize() for i,w in enumerate(re.sub(r"\s+"," ",str(n)).strip().split()))
UF_NOMES={"AC":"Acre","AL":"Alagoas","AP":"Amapá","AM":"Amazonas","BA":"Bahia","CE":"Ceará","DF":"Distrito Federal","ES":"Espírito Santo","GO":"Goiás","MA":"Maranhão","MT":"Mato Grosso","MS":"Mato Grosso do Sul","MG":"Minas Gerais","PA":"Pará","PB":"Paraíba","PR":"Paraná","PE":"Pernambuco","PI":"Piauí","RJ":"Rio de Janeiro","RN":"Rio Grande do Norte","RS":"Rio Grande do Sul","RO":"Rondônia","RR":"Roraima","SC":"Santa Catarina","SP":"São Paulo","SE":"Sergipe","TO":"Tocantins"}
# código TR do número CNJ (segmento J=8, justiça estadual) -> UF
_CNJ_TR_UF={"01":"AC","02":"AL","03":"AP","04":"AM","05":"BA","06":"CE","07":"DF","08":"ES","09":"GO","10":"MA","11":"MT","12":"MS","13":"MG","14":"PA","15":"PB","16":"PR","17":"PE","18":"PI","19":"RJ","20":"RN","21":"RS","22":"RO","23":"RR","24":"SC","25":"SE","26":"SP","27":"TO"}
def _uf_processo(pr):
 """UF do processo pelo tribunal (TJMA, TRT10...) ou pelo segmento do número CNJ. Nunca chuta."""
 trib=str(pr.get("tribunal") or pr.get("tribunal_datajud") or "").upper()
 m=re.match(r"TJ([A-Z]{2})$",trib)
 if m and m.group(1) in UF_NOMES:return m.group(1)
 num=re.sub(r"\D","",str(pr.get("numero_cnj") or ""))
 if len(num)==20 and num[13]=="8":return _CNJ_TR_UF.get(num[14:16],"")
 return ""
def _area_vara(pr):
 """Classifica a vara/área (cível, criminal...) pela classe e pelo órgão julgador retornados."""
 t=" ".join(str(pr.get(k) or "") for k in ("classe_datajud","classe","orgao_julgador")).lower()
 orgaos=" ".join(str(d.get("orgao") or "") for d in (pr.get("detalhes_publicacoes") or [])).lower();t+=" "+orgaos
 if any(k in t for k in ("execução penal","execucao penal","vara de execuções","vara de execucoes")):return "Execução penal"
 if any(k in t for k in ("criminal","penal","crime","júri","juri","violência doméstica","violencia domestica","inquérito","inquerito","habeas")):return "Criminal"
 if any(k in t for k in ("trabalh","trt")):return "Trabalhista"
 if any(k in t for k in ("família","familia","sucessões","sucessoes","órfãos","orfaos")):return "Família e sucessões"
 if any(k in t for k in ("fazenda pública","fazenda publica","execução fiscal","execucao fiscal","tributár","tributar")):return "Fazenda pública / fiscal"
 if any(k in t for k in ("juizado","jec","jecrim")):return "Juizado especial"
 if any(k in t for k in ("cível","civel","procedimento comum","indeniza","cobrança","cobranca","cumprimento de sentença","cumprimento de sentenca","execução de título","execucao de titulo","monitória","monitoria","usucapião","usucapiao","despejo")):return "Cível"
 return "Outra área (conferir na capa)"
def consulta_externa(doc,nome,djen_cliente=None,datajud_cliente=None,estado=""):
 """Consulta real nas fontes oficiais publicas. Nunca inventa: cada fonte volta com status/erro."""
 fontes=[];processos={};preench={};pubs_total=0;mandados_pub=[];nomes_djen=defaultdict(int)
 nome_busca=(nome or "").strip()
 if len(doc)==14:
  try:
   e=_http_json(f"https://brasilapi.com.br/api/cnpj/v1/{doc}",timeout=12)
   nome_busca=nome_busca or e.get("razao_social","")
   end=", ".join(str(v) for v in [e.get("logradouro"),e.get("numero"),e.get("bairro"),e.get("municipio"),e.get("uf")] if v)
   preench={k:v for k,v in {"nome":e.get("razao_social",""),"cep":e.get("cep",""),"endereco":end,
    "telefone":e.get("ddd_telefone_1",""),"email":e.get("email",""),"profissao":e.get("cnae_fiscal_descricao",""),
    "nascimento":e.get("data_inicio_atividade","")}.items() if v}
   fontes.append({"fonte":"Receita Federal (CNPJ)","status":"✅ consultado — cadastro preenchido com os dados oficiais da empresa"})
  except Exception as ex:
   fontes.append({"fonte":"Receita Federal (CNPJ)","status":"⚠️ não respondeu agora: "+_erro_fonte(ex)})
 # DJEN: descoberta nacional por nome da parte (ou pelo documento no texto da publicacao)
 from datetime import date as _date
 fim=_date.today();ini=fim-timedelta(days=730)
 params={"itensPorPagina":100,"pagina":1,"dataDisponibilizacaoInicio":ini.isoformat(),"dataDisponibilizacaoFim":fim.isoformat()}
 if len(nome_busca)>=5:params["nomeParte"]=nome_busca
 elif doc:params["texto"]=f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}" if len(doc)==11 else doc
 try:
  # O DJEN bloqueia servidores fora do Brasil (403): o navegador do advogado (IP brasileiro)
  # consulta direto e envia as publicacoes; sem isso, o servidor tenta e mostra o erro real.
  d=djen_cliente if isinstance(djen_cliente,dict) and isinstance(djen_cliente.get("items"),list) else _http_json("https://comunicaapi.pje.jus.br/api/v1/comunicacao?"+urllib.parse.urlencode(params),timeout=18)
  items=d.get("items") or [];pubs_total=d.get("count",len(items))
  for it in items:
   num=re.sub(r"\D","",str(it.get("numero_processo") or ""))
   if not num:continue
   for _n in _nome_djen(it):
    _limpo=re.sub(r"\s+"," ",_n).strip(" .,-")
    if len(_limpo)>=5 and not re.search(r"\b(OAB|ADVOGAD|MINISTÉRIO PÚBLICO|MINISTERIO PUBLICO)\b",_limpo,re.I):nomes_djen[_limpo.upper()]+=1
   pr=processos.setdefault(num,{"numero_cnj":num,"numero_formatado":it.get("numeroprocessocommascara") or num,
    "tribunal":it.get("siglaTribunal",""),"classe":it.get("nomeClasse",""),"publicacoes":0,"ultima_publicacao":"","tipos":[],
    "detalhes_publicacoes":[],"partes":[],"advogados":[]})
   pr["publicacoes"]+=1
   _dt=str(it.get("data_disponibilizacao") or "")[:10]
   if len(pr["detalhes_publicacoes"])<10:
    pr["detalhes_publicacoes"].append({"data":_dt,"tipo":it.get("tipoComunicacao",""),
     "orgao":it.get("nomeOrgao") or it.get("nome_orgao",""),"classe":it.get("nomeClasse",""),
     "texto":re.sub(r"<[^>]+>"," ",str(it.get("texto") or ""))[:3000].strip()})
   for _d in (it.get("destinatarios") or []):
    if isinstance(_d,dict) and str(_d.get("nome") or "").strip():
     _p={"nome":str(_d["nome"]).strip(),"polo":str(_d.get("polo") or "").strip()}
     if _p not in pr["partes"] and len(pr["partes"])<12:pr["partes"].append(_p)
   for _da in (it.get("destinatarioadvogados") or it.get("destinatarios_advogados") or []):
    _adv=(_da.get("advogado") or _da) if isinstance(_da,dict) else {}
    if isinstance(_adv,dict) and str(_adv.get("nome") or "").strip():
     _oab=" ".join(str(v) for v in (_adv.get("numero_oab") or _adv.get("numeroOab"),_adv.get("uf_oab") or _adv.get("ufOab")) if v)
     _a={"nome":str(_adv["nome"]).strip(),"oab":_oab}
     if _a not in pr["advogados"] and len(pr["advogados"])<12:pr["advogados"].append(_a)
   dt=str(it.get("data_disponibilizacao") or "")[:10]
   if dt>pr["ultima_publicacao"]:pr["ultima_publicacao"]=dt
   if it.get("tipoComunicacao") and it["tipoComunicacao"] not in pr["tipos"]:pr["tipos"].append(it["tipoComunicacao"])
   texto=(it.get("texto") or "").lower()
   if "mandado de pris" in texto or "prisão preventiva" in texto or "prisao preventiva" in texto:
    mandados_pub.append({"numero_cnj":num,"tribunal":it.get("siglaTribunal",""),"data":dt})
  fontes.append({"fonte":"DJEN/CNJ — publicações nacionais (TJ, TRF, TRT, STJ e demais tribunais)",
   "status":f"✅ consultado por {'nome da parte' if 'nomeParte' in params else 'documento no texto'}{' pelo aparelho do advogado' if djen_cliente else ''}: {pubs_total} publicação(ões), {len(processos)} processo(s) nos últimos 2 anos"})
 except Exception as ex:
  fontes.append({"fonte":"DJEN/CNJ — publicações nacionais","status":"⚠️ não respondeu agora: "+_erro_fonte(ex)})
 nome_extraido="";candidatos_nome=[]
 if nomes_djen:
  ordenados=sorted(nomes_djen.items(),key=lambda x:(-x[1],x[0]))
  candidatos_nome=[{"nome":_nome_bonito(n),"publicacoes":q} for n,q in ordenados[:5]]
  # só preenche se um nome domina (ou é o único); empate não chuta pessoa errada
  if len(ordenados)==1 or ordenados[0][1]>ordenados[1][1]:nome_extraido=_nome_bonito(ordenados[0][0])
  if nome_extraido and not nome_busca:
   nome_busca=nome_extraido;preench.setdefault("nome",nome_extraido)
 for _pr in processos.values():_pr["detalhes_publicacoes"].sort(key=lambda p:p["data"],reverse=True)
 # DataJud: capa e movimentacoes de cada processo encontrado
 lista=list(processos.values())[:12]
 if lista:
  def enriquece(pr):
   try:
    r=(datajud_cliente or {}).get(pr["numero_cnj"]) or _datajud_processo(pr["tribunal"],pr["numero_cnj"])
    if r:pr.update({k:v for k,v in r.items() if k in ("encontrado_datajud","classe_datajud","assuntos","orgao_julgador","grau","data_ajuizamento","ultima_atualizacao","movimentos","tribunal_datajud","sistema","formato","nivel_sigilo","total_movimentos")})
    return bool(r)
   except Exception:return False
  with ThreadPoolExecutor(max_workers=6) as ex:oks=list(ex.map(enriquece,lista))
  fontes.append({"fonte":"DataJud/CNJ — capa e movimentações (1ª e 2ª instância, TJ/TRF/TRT/STJ)",
   "status":f"✅ consultado{' pelo aparelho do advogado' if datajud_cliente else ''} em {sum(oks)}/{len(lista)} processo(s)" if any(oks) else "⚠️ não respondeu agora (timeout/bloqueio) — processos do DJEN acima continuam válidos"})
 else:
  fontes.append({"fonte":"DataJud/CNJ — capa e movimentações","status":"aguardando número de processo (o DataJud não busca por CPF/CNPJ nem por nome — só pelo número CNJ)"})
 fontes.append({"fonte":"STF","status":"sem índice público no DataJud/DJEN — consulta própria no portal do STF"})
 estado=(estado or "").upper().strip()
 if estado not in UF_NOMES:estado=""
 for pr in processos.values():
  pr["uf"]=_uf_processo(pr);pr["estado_nome"]=UF_NOMES.get(pr["uf"],"")
  pr["area_vara"]=_area_vara(pr);pr["no_estado_selecionado"]=bool(estado and pr["uf"]==estado)
 ordenados=sorted(processos.values(),key=lambda x:(0 if x["no_estado_selecionado"] else 1,x["ultima_publicacao"]),reverse=False)
 ordenados=sorted(ordenados,key=lambda x:x["ultima_publicacao"],reverse=True)
 ordenados=sorted(ordenados,key=lambda x:0 if x["no_estado_selecionado"] else 1)
 por_uf={};por_area={}
 for pr in ordenados:
  por_uf[pr["uf"] or "sem UF identificada"]=por_uf.get(pr["uf"] or "sem UF identificada",0)+1
  por_area[pr["area_vara"]]=por_area.get(pr["area_vara"],0)+1
 varredura={"estado_selecionado":estado,"estado_nome":UF_NOMES.get(estado,""),
  "processos_no_estado":sum(1 for pr in ordenados if pr["no_estado_selecionado"]),
  "processos_nacional":len(ordenados),"por_uf":por_uf,"por_area":por_area,
  "civel":por_area.get("Cível",0),"criminal":por_area.get("Criminal",0)+por_area.get("Execução penal",0)}
 return {"estado_selecionado":estado,"varredura":varredura,"nome_buscado":nome_busca,"nome_extraido":nome_extraido if 'nome_extraido' in locals() else "","candidatos_nome":candidatos_nome if 'candidatos_nome' in locals() else [],"fontes":fontes,"processos":ordenados,
  "publicacoes_total":pubs_total,"mandados_publicacoes":mandados_pub,"preenchimento":preench,
  "aviso":"Consulta externa oficial: DJEN/CNJ descobre os processos pelo nome da parte e o DataJud/CNJ traz capa/movimentações pelo número. O CNJ não permite buscar por CPF/CNPJ (proteção de dados pessoais) — por isso o nome completo é necessário. Resultado é das publicações dos últimos 2 anos; ausência de publicação não prova que não existe processo."}
class ConsultaDocIn(BaseModel):documento:str="";nome:str="";estado:str="";djen:dict|None=None;datajud:dict|None=None
def _doc_valido(d):
 if len(d)==11:
  if len(set(d))==1:return False
  for n in (9,10):
   soma=sum(int(d[i])*(n+1-i) for i in range(n));r=(soma*10)%11
   if (0 if r==10 else r)!=int(d[n]):return False
  return True
 if len(d)==14:
  if len(set(d))==1:return False
  for n in (12,13):
   soma=0;pos=n-7
   for i in range(n):
    soma+=int(d[i])*pos;pos-=1
    if pos<2:pos=9
   r=soma%11
   if (0 if r<2 else 11-r)!=int(d[n]):return False
  return True
 return False
@app.post("/api/clientes/consultar-documento")
def consultar_documento(b:ConsultaDocIn,authorization:str|None=Header(None)):
 """Consulta externa oficial (DJEN/CNJ por nome + DataJud por processo + Receita p/ CNPJ)
 e registros do escritorio como complemento. Nunca inventa resultado."""
 p=auth(authorization);check_module(p,"clientes");tid=tenant(p)
 doc=re.sub(r"\D","",b.documento or "")
 if doc and not _doc_valido(doc):raise HTTPException(400,"CPF/CNPJ inválido. Confira os números antes de consultar.")
 if not doc and len((b.nome or "").strip())<5:raise HTTPException(400,"Informe o nome completo ou um CPF/CNPJ válido para consultar.")
 with Session() as s:
  rows=[rec(x) for x in s.query(Record).filter_by(tenant_id=tid).all()]
  def digits(v):return re.sub(r"\D","",str(v or ""))
  cliente=next((x for x in rows if x["module"]=="clientes" and digits(x.get("documento"))==doc),None)
  nome=(cliente or {}).get("nome","") or (b.nome or "").strip()
  externo=consulta_externa(doc,nome,b.djen,b.datajud,b.estado)
  def ligado(x):
   return (cliente and str(x.get("cliente_id") or "")==str(cliente["id"])) or (nome and x.get("cliente")==nome) or digits(x.get("documento"))==doc or digits(x.get("cpf"))==doc or digits(x.get("cnpj"))==doc
  procs=[x for x in rows if x["module"]=="processos" and ligado(x)]
  cnjs={x.get("numero_cnj") for x in procs};pids={str(x["id"]) for x in procs}
  def do_proc(x):return str(x.get("processo_id") or "") in pids or x.get("processo") in cnjs
  rel={m:[x for x in rows if x["module"]==m and (ligado(x) or do_proc(x))] for m in ("movimentacoes","publicacoes","financeiro","agenda","execucao_penal","documentos","atendimentos")}
  texto=lambda x:" ".join(str(v) for v in x.values()).lower()
  mandados=[x for x in procs+rel["publicacoes"]+rel["movimentacoes"]+rel["execucao_penal"] if any(t in texto(x) for t in ("mandado de prisão","mandado de prisao","prisão preventiva","prisao preventiva","mandado em aberto"))]
  hoje=__import__("datetime").date.today().isoformat()
  pendencias={"financeiro_aberto":[x for x in rel["financeiro"] if x.get("status") not in ("pago","cancelado")],
   "prazos_vencidos":[x for x in rel["agenda"] if str(x.get("data",""))<hoje and x.get("status") not in ("concluído","concluido","cancelado")],
   "execucao_penal":rel["execucao_penal"]}
  fontes=externo["fontes"]
  resumo={"processos_total":len(procs),"processos_abertos":len([x for x in procs if x.get("status") not in ("encerrado","arquivado")]),
   "mandados_registrados":len(mandados),"pendencias_financeiras":len(pendencias["financeiro_aberto"]),
   "prazos_vencidos":len(pendencias["prazos_vencidos"]),"execucoes_penais":len(rel["execucao_penal"])}
  pasta={"documento":doc,"tipo":"Pessoa jurídica" if len(doc)==14 else "Pessoa física","cliente_id":(cliente or {}).get("id"),
   "cliente_nome":nome,"estado_selecionado":externo.get("estado_selecionado",""),"varredura":externo.get("varredura",{}),"resumo":resumo,"processos":[x.get("numero_cnj") for x in procs],
   "consultado_em":now().isoformat(),"origem":"consulta externa oficial DJEN/DataJud/CNJ + registros do escritório",
   "processos_externos":[x["numero_cnj"] for x in externo["processos"]],"publicacoes_total":externo["publicacoes_total"],
   "nome_extraido_djen":externo.get("nome_extraido",""),"candidatos_nome":externo.get("candidatos_nome",[]),
   "detalhe_processos_externos":[{"numero":x.get("numero_formatado") or x["numero_cnj"],"tribunal":x.get("tribunal",""),"classe":x.get("classe_datajud") or x.get("classe",""),"ultima_publicacao":x.get("ultima_publicacao",""),
   "orgao_julgador":x.get("orgao_julgador",""),"uf":x.get("uf",""),"area_vara":x.get("area_vara",""),"grau":x.get("grau",""),"assuntos":x.get("assuntos",[]),"data_ajuizamento":x.get("data_ajuizamento",""),
   "partes":x.get("partes",[]),"advogados":x.get("advogados",[]),"movimentos":(x.get("movimentos") or [])[:10],
   "publicacoes_detalhe":[{"data":p.get("data",""),"tipo":p.get("tipo",""),"orgao":p.get("orgao","")} for p in (x.get("detalhes_publicacoes") or [])]} for x in externo["processos"]]}
  reg=Record(tenant_id=tid,module="consultas",data=json.dumps(pasta,ensure_ascii=False));s.add(reg)
  audit(s,p,"consulta_cpf_cnpj",doc[-4:]);s.commit();pasta["id"]=reg.id
  preenchimento={}
  if cliente:
   preenchimento={k:cliente.get(k,"") for k in ("nome","tipo","documento","rg","nascimento","estado_civil","profissao","nacionalidade","cep","endereco","telefone","whatsapp","email","advogado_responsavel","representante","documentos","observacao")}
  else:
   preenchimento={"documento":b.documento,"tipo":pasta["tipo"]}
  for k,v in externo["preenchimento"].items():
   if v and not preenchimento.get(k):preenchimento[k]=v
  if (b.nome or "").strip():preenchimento.pop("nome",None)  # nunca sobrescreve o nome digitado
  elif externo.get("nome_extraido") and not preenchimento.get("nome"):preenchimento["nome"]=externo["nome_extraido"]
  if externo["processos"] and not preenchimento.get("observacao"):
   linhas=[f"Consulta CNJ/DJEN em {now().date().isoformat()}: {len(externo['processos'])} processo(s), {externo['publicacoes_total']} publicação(ões) nos últimos 2 anos."]
   linhas+=[f"• {x.get('numero_formatado') or x['numero_cnj']} — {x.get('tribunal','')} {x.get('classe_datajud') or x.get('classe','')} (última publicação {x.get('ultima_publicacao') or '-'})" for x in externo["processos"][:8]]
   if externo["mandados_publicacoes"]:linhas.append("⚠️ Publicação com mandado de prisão — conferir.")
   preenchimento["observacao"]="\n".join(linhas)
  for v in [procs,mandados]+list(rel.values())+list(pendencias.values()):
   for x in v:x.pop("portal_token",None);x.pop("conteudo_b64",None);x.pop("foto",None)
  resumo["processos_externos"]=len(externo["processos"]);resumo["publicacoes_externas"]=externo["publicacoes_total"]
  resumo["mandados_publicacoes"]=len(externo["mandados_publicacoes"])
  return {"encontrado":bool(cliente),"preenchimento":preenchimento,"resumo":resumo,"processos":procs,"externo":externo,
   "mandados_registrados":mandados,"pendencias":pendencias,"pasta_consulta":pasta,"fontes_externas":fontes,
   "aviso":externo["aviso"]}

@app.post("/api/consulta-processual")
def consulta_processual(b:ConsultaDocIn,authorization:str|None=Header(None)):
 """Aba CONSULTA PROCESSUAL: mesma consulta oficial do cadastro do cliente
 (DJEN/CNJ nacional + DataJud), com estado selecionado em destaque na
 varredura, classificação por vara/área e alerta de mandado de prisão."""
 return consultar_documento(b,authorization)

# ---- Push / notificações diárias (banco de informações) ----
from zoneinfo import ZoneInfo
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature,encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
FORTALEZA=ZoneInfo("America/Fortaleza")
def _b64u(b):return base64.urlsafe_b64encode(b).decode().rstrip("=")
def _b64ud(x):return base64.urlsafe_b64decode(x+"="*(-len(x)%4))
def _vapid(s):
 cfg=s.query(PushConfig).filter_by(id=1).first()
 if cfg:return cfg
 priv=ec.generate_private_key(ec.SECP256R1())
 raw=priv.private_numbers().private_value.to_bytes(32,"big")
 pub=priv.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
 cfg=PushConfig(id=1,private_enc=FERNET.encrypt(raw).decode(),public_b64=_b64u(pub));s.add(cfg);s.commit();return cfg
def _vapid_priv(cfg):
 raw=FERNET.decrypt(cfg.private_enc.encode());return ec.derive_private_key(int.from_bytes(raw,"big"),ec.SECP256R1())
def _webpush_send(sub,titulo,corpo,url="/"):
 """Envia Web Push real (RFC 8291/8292) ao serviço de push do navegador. Retorna (ok, detalhe)."""
 if sub.endpoint.startswith("local://"):return False,"aparelho local (sem push externo): aviso ao abrir o sistema"
 try:
  ua_pub=_b64ud(sub.p256dh);auth_secret=_b64ud(sub.auth_key)
  if len(ua_pub)!=65:return False,"chave do aparelho inválida"
  ua_key=ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),ua_pub)
  eph=ec.generate_private_key(ec.SECP256R1())
  as_pub=eph.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
  shared=eph.exchange(ec.ECDH(),ua_key)
  prk=hmac.new(auth_secret,shared,hashlib.sha256).digest()
  ikm=hmac.new(prk,b"WebPush: info\x00"+ua_pub+as_pub+b"\x01",hashlib.sha256).digest()
  salt=secrets.token_bytes(16);prk2=hmac.new(salt,ikm,hashlib.sha256).digest()
  cek=hmac.new(prk2,b"Content-Encoding: aes128gcm\x00\x01",hashlib.sha256).digest()[:16]
  nonce=hmac.new(prk2,b"Content-Encoding: nonce\x00\x01",hashlib.sha256).digest()[:12]
  payload=json.dumps({"title":titulo,"body":corpo,"url":url},ensure_ascii=False).encode()
  ct=AESGCM(cek).encrypt(nonce,payload+b"\x02",None)
  body=salt+struct.pack(">I",4096)+bytes([len(as_pub)])+as_pub+ct
  with Session() as s2:cfg=_vapid(s2);priv=_vapid_priv(cfg);pub=cfg.public_b64
  aud="{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(sub.endpoint))
  header=_b64u(json.dumps({"typ":"JWT","alg":"ES256"}).encode())
  claims=_b64u(json.dumps({"aud":aud,"exp":int(time.time())+12*3600,"sub":"mailto:nexcellcx@gmail.com"}).encode())
  sig_der=priv.sign(f"{header}.{claims}".encode(),ec.ECDSA(hashes.SHA256()))
  r_,s_=decode_dss_signature(sig_der);jwt=f"{header}.{claims}.{_b64u(r_.to_bytes(32,'big')+s_.to_bytes(32,'big'))}"
  req=urllib.request.Request(sub.endpoint,data=body,method="POST",headers={
   "Authorization":f"vapid t={jwt}, k={pub}","Content-Encoding":"aes128gcm",
   "Content-Type":"application/octet-stream","TTL":"86400","Urgency":"high"})
  with urllib.request.urlopen(req,timeout=12) as resp:return resp.status in (200,201,202),f"push aceito ({resp.status})"
 except urllib.error.HTTPError as e:
  return False,f"serviço de push respondeu {e.code}"
 except Exception as e:
  return False,f"não foi possível enviar agora ({type(e).__name__})"
def _resumo_diario(tid,cliente_id=0,cliente_nome=""):
 hoje=datetime.now(FORTALEZA).date();h=hoje.isoformat();amanha=(hoje+timedelta(days=1)).isoformat();semana=(hoje+timedelta(days=7)).isoformat();ontem=(hoje-timedelta(days=1)).isoformat()
 with Session() as s:rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid).all()]
 procs=[x for x in rows if x["module"]=="processos" and (not cliente_id or str(x.get("cliente_id") or "")==str(cliente_id) or (cliente_nome and x.get("cliente")==cliente_nome))]
 nums={pr.get("numero_cnj") for pr in procs};pids={str(pr["id"]) for pr in procs}
 def do_cli(x):
  if not cliente_id and not cliente_nome:return True
  return (cliente_nome and x.get("cliente")==cliente_nome) or str(x.get("cliente_id") or "")==str(cliente_id) or x.get("processo") in nums or str(x.get("processo_id") or "") in pids
 ag=[x for x in rows if x["module"]=="agenda" and do_cli(x)]
 def aberto(x):return str(x.get("status") or "").lower() not in ("concluído","concluido","cancelado","cumprido")
 prazos_v=[x for x in ag if x.get("tipo")=="prazo" and str(x.get("data",""))<h and aberto(x)]
 prazos_h=[x for x in ag if x.get("tipo")=="prazo" and h<=str(x.get("data",""))<=amanha and aberto(x)]
 aud=[x for x in ag if x.get("tipo")=="audiência" and h<=str(x.get("data_audiencia") or x.get("data",""))<=semana and aberto(x)]
 aud_amanha=[x for x in ag if str(x.get("data_audiencia") or (x.get("data") if x.get("tipo")=="audiência" else ""))==amanha and aberto(x)]
 defesa=[x for x in ag if str(x.get("data_prazo_defesa") or "") in (h,amanha) and aberto(x)]
 movs=[x for x in rows if x["module"] in ("movimentacoes","publicacoes") and do_cli(x) and str(x.get("data",""))>=ontem]
 movs=sorted(movs,key=lambda x:str(x.get("data","")),reverse=True)[:5]
 itens=[]
 for x in prazos_v[:3]:itens.append(f"⏰ Prazo vencido: {x.get('titulo') or 'prazo'} ({str(x.get('data',''))[8:10]}/{str(x.get('data',''))[5:7]})")
 for x in prazos_h[:3]:itens.append(f"⏰ Prazo próximo: {x.get('titulo') or 'prazo'} ({str(x.get('data',''))[8:10]}/{str(x.get('data',''))[5:7]}{(' '+str(x.get('hora'))) if x.get('hora') else ''})")
 for x in aud_amanha[:3]:itens.append(f"🚨 AUDIÊNCIA AMANHÃ: {x.get('titulo') or 'audiência'}{(' — '+str(x.get('cliente'))) if x.get('cliente') else ''} ({amanha[8:10]}/{amanha[5:7]}{(' às '+str(x.get('hora_audiencia') or x.get('hora'))) if (x.get('hora_audiencia') or x.get('hora')) else ''}){(' · '+str(x.get('local'))) if x.get('local') else ''}")
 for x in defesa[:3]:itens.append(f"🛡️ Prazo de defesa: {x.get('cliente') or x.get('titulo') or ''} ({str(x.get('data_prazo_defesa',''))[8:10]}/{str(x.get('data_prazo_defesa',''))[5:7]})")
 for x in aud[:3]:
  if x not in aud_amanha:itens.append(f"⚖️ Audiência: {x.get('titulo') or 'audiência'} ({str(x.get('data_audiencia') or x.get('data',''))[8:10]}/{str(x.get('data_audiencia') or x.get('data',''))[5:7]}{(' '+str(x.get('hora_audiencia') or x.get('hora'))) if (x.get('hora_audiencia') or x.get('hora')) else ''})")
 for x in movs[:3]:itens.append(f"📰 Movimentação: {x.get('titulo') or x.get('resumo') or 'nova movimentação'}")
 total=len(prazos_v)+len(prazos_h)+len(aud)+len(defesa)+len(movs)
 quem=f" de {cliente_nome}" if cliente_nome else ""
 titulo=f"🔔 ADVOCACIA PRO — resumo do dia{quem}"
 corpo=(" · ".join(itens) if itens else "Sem prazos, audiências ou movimentações novas para hoje. ✅")
 return {"data":h,"titulo":titulo,"corpo":corpo,"itens":itens,"total":total,
  "prazos_vencidos":len(prazos_v),"prazos_24h":len(prazos_h),"audiencias_semana":len(aud),"audiencias_amanha":len(aud_amanha),"prazos_defesa":len(defesa),"movimentacoes_recentes":len(movs)}
def _gravar_notif(tid,cliente_id,cliente_nome,tipo,resumo):
 with Session() as s:
  existe=s.query(PushNotif).filter_by(tenant_id=tid,cliente_id=cliente_id or 0,tipo=tipo,data_ref=resumo["data"]).first()
  if not existe:
   s.add(PushNotif(tenant_id=tid,cliente_id=cliente_id or 0,cliente_nome=cliente_nome or "",tipo=tipo,titulo=resumo["titulo"],corpo=resumo["corpo"],data_ref=resumo["data"]));s.commit()
def _enviar_diario(tid=None,forcar=False):
 hoje=datetime.now(FORTALEZA).date().isoformat();enviados=0;detalhes=[]
 with Session() as s:
  q=s.query(PushSub).filter_by(ativo=1)
  if tid is not None:q=q.filter_by(tenant_id=tid)
  subs=q.all()
  for sub in subs:
   if not forcar and sub.ultimo_diario==hoje:continue
   resumo=_resumo_diario(sub.tenant_id,sub.cliente_id or 0,sub.cliente_nome or "")
   _gravar_notif(sub.tenant_id,sub.cliente_id or 0,sub.cliente_nome or "","diario",resumo)
   ok,det=_webpush_send(sub,resumo["titulo"],resumo["corpo"])
   detalhes.append({"cliente":sub.cliente_nome or "escritório","ok":ok,"detalhe":det})
   if ok:
    enviados+=1;sub.ultimo_diario=hoje;s.commit()
   elif "respondeu 404" in det or "respondeu 410" in det:
    sub.ativo=0;s.commit()
 return {"enviados":enviados,"detalhes":detalhes,"data":hoje}
def _push_scheduler():
 while True:
  try:
   agora=datetime.now(FORTALEZA)
   if agora.hour>=8:_enviar_diario();_enviar_vespera()
  except Exception:pass
  time.sleep(1800)
if DB.startswith("postgresql") and os.environ.get("PUSH_DIARIO","1")!="0":
 threading.Thread(target=_push_scheduler,daemon=True).start()
class PushIn(BaseModel):
 subscription:dict={};cliente_id:int=0;cliente_nome:str="";horario:str="08:00";bip:bool=True
class PushEnvioIn(BaseModel):
 cliente_id:int=0;forcar:bool=False
@app.get("/sw.js")
def sw():return FileResponse(BASE/"static/sw.js",media_type="application/javascript",headers={"Service-Worker-Allowed":"/"})
@app.get("/manifest.webmanifest")
def manifest():return FileResponse(BASE/"static/manifest.webmanifest",media_type="application/manifest+json")
@app.get("/icon.svg")
def icon():return FileResponse(BASE/"static/icon.svg",media_type="image/svg+xml")
@app.get("/api/push/chave-publica")
def push_chave(authorization:str|None=Header(None)):
 auth(authorization)
 with Session() as s:return {"public_key":_vapid(s).public_b64,"aviso":"Push real do navegador (Web Push/VAPID). O aparelho precisa autorizar as notificações."}
@app.post("/api/push/assinar",status_code=201)
def push_assinar(b:PushIn,request:Request,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);sub=b.subscription or {}
 endpoint=str(sub.get("endpoint") or "").strip();keys=sub.get("keys") or {}
 local=endpoint.startswith("local://")
 if not local and not endpoint.startswith("https://"):raise HTTPException(400,"Assinatura de push inválida neste aparelho.")
 if not local and (not keys.get("p256dh") or not keys.get("auth")):raise HTTPException(400,"O navegador não entregou as chaves de push. Ative as notificações e tente de novo.")
 cliente_nome=(b.cliente_nome or "").strip()
 if b.cliente_id:
  with Session() as s:
   cli=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tid,module="clientes").first()
   if not cli:raise HTTPException(404,"Cliente não encontrado para ligar o push.")
   cliente_nome=json.loads(cli.data).get("nome") or cliente_nome
 horario=b.horario if re.fullmatch(r"\d{2}:\d{2}",b.horario or "") else "08:00"
 with Session() as s:
  reg=s.query(PushSub).filter_by(endpoint=endpoint).first()
  if not reg:reg=PushSub(endpoint=endpoint);s.add(reg)
  reg.tenant_id=tid;reg.user_id=p["uid"];reg.cliente_id=b.cliente_id or 0;reg.cliente_nome=cliente_nome
  reg.p256dh=str(keys.get("p256dh") or "");reg.auth_key=str(keys.get("auth") or "")
  reg.user_agent=(request.headers.get("user-agent") or "")[:300];reg.horario=horario;reg.bip=1 if b.bip else 0;reg.ativo=1
  audit(s,p,"push assinar",cliente_nome or "escritório");s.commit()
  return {"ok":True,"id":reg.id,"cliente":cliente_nome or "escritório","horario":horario,"bip":bool(reg.bip),
   "tipo":"local" if local else "push",
   "aviso":("Aparelho cadastrado no banco de informações. Neste navegador o aviso diário aparece ao abrir o sistema (instale o aplicativo para push em segundo plano)."
            if local else "Aparelho cadastrado no banco de informações e ligado ao push. Resumo diário a partir das 8h (horário de Fortaleza) e conferência ao abrir o sistema.")}
@app.get("/api/push/assinaturas")
def push_lista(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  items=[{"id":x.id,"cliente_id":x.cliente_id,"cliente":x.cliente_nome or "escritório","horario":x.horario,"bip":bool(x.bip),
   "tipo":"local" if x.endpoint.startswith("local://") else "push","ativo":bool(x.ativo),"ultimo_diario":x.ultimo_diario}
   for x in s.query(PushSub).filter_by(tenant_id=tenant(p)).order_by(PushSub.id.desc()).all()]
  notifs=[{"id":x.id,"cliente":x.cliente_nome or "escritório","tipo":x.tipo,"titulo":x.titulo,"corpo":x.corpo,"data":x.data_ref}
   for x in s.query(PushNotif).filter_by(tenant_id=tenant(p)).order_by(PushNotif.id.desc()).limit(20).all()]
  return {"items":items,"notificacoes":notifs}
@app.delete("/api/push/assinaturas/{sid}")
def push_remover(sid:int,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  reg=s.query(PushSub).filter_by(id=sid,tenant_id=tenant(p)).first()
  if not reg:raise HTTPException(404,"Aparelho não encontrado")
  s.delete(reg);audit(s,p,"push remover",sid);s.commit();return {"ok":True}
@app.get("/api/push/diario")
def push_diario(cliente_id:int=0,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);nome=""
 if cliente_id:
  with Session() as s:
   cli=s.query(Record).filter_by(id=cliente_id,tenant_id=tid,module="clientes").first()
   if not cli:raise HTTPException(404,"Cliente não encontrado")
   nome=json.loads(cli.data).get("nome") or ""
 resumo=_resumo_diario(tid,cliente_id,nome);_gravar_notif(tid,cliente_id,nome,"diario",resumo);return resumo
@app.post("/api/push/diario/enviar")
def push_diario_enviar(b:PushEnvioIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 resultado=_enviar_diario(tid=tid,forcar=b.forcar);vespera=_enviar_vespera(tid=tid);nome=""
 if b.cliente_id:
  with Session() as s:
   cli=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tid,module="clientes").first()
   if cli:nome=json.loads(cli.data).get("nome") or ""
 resumo=_resumo_diario(tid,b.cliente_id,nome)
 return {**resultado,"vespera":vespera,"resumo":resumo,
  "aviso":"Diário enviado aos aparelhos com push ativo. Aparelho local/sem push recebe o aviso ao abrir o sistema. Servidor gratuito pode dormir: ao abrir, o sistema confere e avisa se ainda não avisou hoje."}
@app.post("/api/push/teste")
def push_teste(b:PushEnvioIn,authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  q=s.query(PushSub).filter_by(tenant_id=tid,ativo=1)
  if b.cliente_id:q=q.filter_by(cliente_id=b.cliente_id)
  subs=q.all()
  if not subs:raise HTTPException(400,"Nenhum aparelho cadastrado ainda. Toque em Ativar notificações neste aparelho (ou Push deste cliente no cadastro do cliente).")
  titulo="🔔 ADVOCACIA PRO — teste de notificação";corpo="Bip de alerta funcionando. Você receberá o resumo diário de prazos, audiências e movimentações."
  enviados=0;detalhes=[]
  for sub in subs:
   ok,det=_webpush_send(sub,titulo,corpo);detalhes.append({"cliente":sub.cliente_nome or "escritório","ok":ok,"detalhe":det})
   if ok:enviados+=1
   elif "respondeu 404" in det or "respondeu 410" in det:sub.ativo=0
  s.add(PushNotif(tenant_id=tid,cliente_id=b.cliente_id or 0,tipo="teste",titulo=titulo,corpo=corpo,data_ref=datetime.now(FORTALEZA).date().isoformat()))
  audit(s,p,"push teste",enviados);s.commit()
  return {"ok":True,"enviados":enviados,"detalhes":detalhes,"titulo":titulo,"corpo":corpo}


# ---- Agenda moderna: cliente cadastrado, notificação oficial, prazo de defesa,
# audiência e aviso push na véspera (um dia antes), clicável e com link WhatsApp ----
def _fmt_data_br(x):
 x=str(x or "")[:10];return f"{x[8:10]}/{x[5:7]}/{x[:4]}" if len(x)==10 else x
def _avisos_agenda(tid):
 hoje=datetime.now(FORTALEZA).date();amanha=(hoje+timedelta(days=1)).isoformat();h=hoje.isoformat()
 with Session() as s:rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid,module="agenda").all()]
 out=[]
 for x in rows:
  if str(x.get("status") or "").lower() in ("concluído","concluido","cancelado","cumprido"):continue
  aud=str(x.get("data_audiencia") or (x.get("data") if x.get("tipo")=="audiência" else "") or "")
  defesa=str(x.get("data_prazo_defesa") or "")
  motivos=[]
  if aud==amanha:motivos.append("audiência amanhã")
  if defesa==amanha:motivos.append("prazo de defesa amanhã")
  if defesa==h:motivos.append("prazo de defesa hoje")
  if not motivos:continue
  whats=re.sub(r"\D","",str(x.get("cliente_whatsapp") or ""))
  if whats and not whats.startswith("55"):whats="55"+whats
  texto=(f"Olá {x.get('cliente') or ''}, lembrete do escritório: "
   +(f"sua audiência é amanhã, {_fmt_data_br(aud)}"+(f" às {x.get('hora_audiencia') or x.get('hora')}" if (x.get('hora_audiencia') or x.get('hora')) else "")+(f", por videoconferência. 🔗 Link da audiência: {x.get('link_videoconferencia')}" if x.get('forma_audiencia')=="videoconferencia" and x.get('link_videoconferencia') else (", por videoconferência" if x.get('forma_audiencia')=="videoconferencia" else (f", em {x.get('local')}" if x.get('local') else "")))+". " if aud==amanha else "")
   +(f"o prazo para a defesa é {_fmt_data_br(defesa)}. " if defesa else "")
   +(f"Processo {x.get('processo')}. " if x.get('processo') else "")
   +"Qualquer dúvida, fale com o escritório.")
  out.append({"id":x["id"],"motivos":motivos,"titulo":x.get("titulo") or "Audiência","cliente":x.get("cliente") or "",
   "cliente_id":x.get("cliente_id") or 0,"processo":x.get("processo") or "","data_audiencia":aud,
   "hora_audiencia":x.get("hora_audiencia") or x.get("hora") or "","local":x.get("local") or "","forma_audiencia":x.get("forma_audiencia") or ("videoconferencia" if x.get("link_videoconferencia") else "forum"),"link_videoconferencia":x.get("link_videoconferencia") or "",
   "data_notificacao_oficial":x.get("data_notificacao_oficial") or "","data_prazo_defesa":defesa,
   "responsavel":x.get("responsavel") or "","advogado_id":x.get("advogado_id") or 0,"advogado_oab":x.get("advogado_oab") or "","advogado_seccional":x.get("advogado_seccional") or "","situacao_reu":x.get("situacao_reu") or "","prioridade":x.get("prioridade") or "","status":x.get("status") or "",
   "abrir":f"/?agenda={x['id']}","texto_cliente":texto,
   "link_whatsapp":(f"https://wa.me/{whats}?text="+urllib.parse.quote(texto)) if whats else ("https://wa.me/?text="+urllib.parse.quote(texto))})
 return {"data":h,"amanha":amanha,"total":len(out),"items":out,
  "aviso":"Aviso prévio de um dia antes da audiência (e do prazo de defesa). Toque no aviso para abrir o agendamento; o link do WhatsApp já vai com a mensagem pronta para o cliente."}
def _enviar_vespera(tid=None):
 hoje=datetime.now(FORTALEZA).date().isoformat();enviados=0;detalhes=[]
 with Session() as s:
  q=s.query(PushSub).filter_by(ativo=1)
  if tid is not None:q=q.filter_by(tenant_id=tid)
  subs=q.all()
  tenants=sorted({sub.tenant_id for sub in subs})
  for t in tenants:
   avisos=_avisos_agenda(t)["items"]
   for av in avisos:
    tipo=f"vespera:{av['id']}"[:30]
    with Session() as s2:
     ja=s2.query(PushNotif).filter_by(tenant_id=t,tipo=tipo,data_ref=hoje).first()
    if ja:continue
    titulo="🚨 ADVOCACIA PRO — "+("audiência amanhã" if "audiência amanhã" in av["motivos"] else "prazo de defesa")
    corpo=(("🔴 RÉU PRESO · " if av.get("situacao_reu")=="preso" else ("🟢 Réu em liberdade · " if av.get("situacao_reu")=="liberdade" else ""))+f"{av['cliente'] or av['titulo']} · {_fmt_data_br(av['data_audiencia'] or av['data_prazo_defesa'])}"+(f" às {av['hora_audiencia']}" if av['hora_audiencia'] else "")+(f" · 💻 Videoconferência: {av['link_videoconferencia']}" if av.get('forma_audiencia')=="videoconferencia" and av.get('link_videoconferencia') else (f" · {av['local']}" if av['local'] else ""))+(f" · Processo {av['processo']}" if av['processo'] else "")+". Toque para abrir o agendamento e enviar o link ao cliente.")
    alvo=[sub for sub in subs if sub.tenant_id==t and (not sub.cliente_id or str(sub.cliente_id)==str(av["cliente_id"]))]
    for sub in alvo:
     ok,det=_webpush_send(sub,titulo,corpo,av["abrir"]);detalhes.append({"cliente":sub.cliente_nome or "escritório","agenda_id":av["id"],"ok":ok,"detalhe":det})
     if ok:enviados+=1
    with Session() as s2:
     s2.add(PushNotif(tenant_id=t,cliente_id=int(av["cliente_id"] or 0),cliente_nome=av["cliente"],tipo=tipo,titulo=titulo,corpo=corpo,data_ref=hoje));s2.commit()
 return {"enviados":enviados,"detalhes":detalhes,"data":hoje}
class AgendaIn(BaseModel):
 data:dict={}
@app.post("/api/agenda",status_code=201)
def agenda_criar(b:AgendaIn,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"agenda",True);tid=tenant(p);d=dict(b.data)
 cid=int(d.get("cliente_id") or 0)
 if not cid:raise HTTPException(400,"Pesquise com a lupa 🔎 e selecione o cliente já cadastrado.")
 with Session() as s:
  cli=s.query(Record).filter_by(id=cid,tenant_id=tid,module="clientes").first()
  if not cli:raise HTTPException(404,"Cliente não encontrado. Cadastre o cliente e pesquise com a lupa.")
  cd=json.loads(cli.data)
  pid=int(d.get("processo_id") or 0)
  if pid:
   pr=s.query(Record).filter_by(id=pid,tenant_id=tid,module="processos").first()
   if not pr:raise HTTPException(404,"Processo não encontrado para este escritório.")
   d["processo"]=json.loads(pr.data).get("numero_cnj") or d.get("processo") or ""
 aid=int(d.get("advogado_id") or 0)
 if aid:
  with Session() as s:
   adv=s.query(Record).filter_by(id=aid,tenant_id=tid,module="advogados").first()
   if not adv:raise HTTPException(404,"Advogado não encontrado. Cadastre em Advogados / OAB.")
   ad=json.loads(adv.data);d["responsavel"]=ad.get("nome") or d.get("responsavel") or "";d["advogado_oab"]=ad.get("oab") or "";d["advogado_seccional"]=ad.get("seccional") or ""
 d["cliente"]=cd.get("nome") or d.get("cliente") or "";d["cliente_id"]=cid
 d["cliente_documento"]=cd.get("documento") or "";d["cliente_whatsapp"]=cd.get("whatsapp") or cd.get("telefone") or ""
 d["cliente_email"]=cd.get("email") or "";d["cliente_endereco"]=cd.get("endereco") or ""
 num=re.sub(r"\D","",str(d.get("processo") or ""))
 if num and len(num)==20:d["processo"]=f"{num[:7]}-{num[7:9]}.{num[9:13]}.{num[13]}.{num[14:16]}.{num[16:]}"
 if d.get("tipo")=="audiência" and d.get("data_audiencia"):d["data"]=d["data_audiencia"]
 if d.get("hora_audiencia"):d["hora"]=d["hora_audiencia"]
 forma=str(d.get("forma_audiencia") or ("videoconferencia" if d.get("link_videoconferencia") else "forum")).lower()
 d["forma_audiencia"]="videoconferencia" if forma.startswith("video") else "forum"
 link=str(d.get("link_videoconferencia") or "").strip();d["link_videoconferencia"]=link
 if link and not re.match(r"https?://",link,re.I):raise HTTPException(400,"O link da videoconferência precisa começar com https://")
 sr=str(d.get("situacao_reu") or "").lower();d["situacao_reu"]="preso" if sr.startswith("preso") else ("liberdade" if sr.startswith("liberdade") else "")
 d.setdefault("aviso_vespera","sim");d.setdefault("status","agendado")
 if not d.get("titulo"):
  d["titulo"]=("Audiência — "+d["cliente"]) if d.get("tipo")=="audiência" else ("Prazo de defesa — "+d["cliente"])
 with Session() as s:
  r=Record(tenant_id=tid,module="agenda",data=json.dumps(d,ensure_ascii=False));s.add(r);audit(s,p,"agenda criar",d["cliente"]);s.commit();item=rec(r)
 return {**item,"avisos":_avisos_agenda(tid),
  "aviso":"Agendamento salvo com os dados do cliente cadastrado. O push avisa um dia antes da audiência; ao tocar no aviso, abre este agendamento e o link do WhatsApp vai pronto para o cliente."}
@app.get("/api/agenda/avisos")
def agenda_avisos(authorization:str|None=Header(None)):
 p=auth(authorization);return _avisos_agenda(tenant(p))
@app.post("/api/agenda/avisos/enviar")
def agenda_avisos_enviar(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p);resultado=_enviar_vespera(tid=tid)
 return {**resultado,"avisos":_avisos_agenda(tid),
  "aviso":"Aviso de véspera enviado aos aparelhos com push ativo (uma vez por dia por agendamento). Aparelho local/sem push vê o aviso ao abrir o sistema, no sino de notificações. Servidor gratuito pode dormir: ao abrir, o sistema confere e avisa."}

# ---- Publicações e intimações: quadro, importação DJEN, push automático ----
class PubImportIn(BaseModel):djen:dict|None=None;cliente_id:int=0;advogado_id:int=0
@app.get("/api/publicacoes/quadro")
def publicacoes_quadro(authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"publicacoes");tid=tenant(p)
 with Session() as s:
  rows=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid,module="publicacoes").all()]
  advs=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid,module="advogados").all()]
  clis=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid,module="clientes").all()]
  integ=s.query(Integration).filter_by(tenant_id=tid,name="DJEN").first()
  subs=s.query(PushSub).filter_by(tenant_id=tid,ativo=1).count()
 rows.sort(key=lambda x:str(x.get("data") or ""),reverse=True)
 novas=[x for x in rows if str(x.get("status") or "nova").lower() in ("nova","novo","não lida","nao lida")]
 return {"items":rows,"total":len(rows),"novas":len(novas),
  "advogados":[{"id":a["id"],"nome":a.get("nome") or "","oab":a.get("oab") or "","seccional":a.get("seccional") or "","email":a.get("email") or ""} for a in advs],
  "clientes":[{"id":c["id"],"nome":c.get("nome") or "","whatsapp":c.get("whatsapp") or c.get("telefone") or "","email":c.get("email") or ""} for c in clis],
  "config":{"email_advogado":integ.identifier if integ else "","token_salvo":bool(integ and integ.credentials_enc),
   "status":integ.status if integ else "não conectado","aparelhos_push":subs},
  "aviso":"Importação DJEN/CNJ pelo aparelho do advogado (IP brasileiro): publicações dos clientes/processos cadastrados e do advogado (nome/OAB). Push automático aos aparelhos cadastrados do cliente e do escritório. E-mail/token da API ficam cifrados no sistema, nunca no chat; integração só é considerada conectada após validação oficial."}
@app.post("/api/publicacoes/importar-djen")
def publicacoes_importar(b:PubImportIn,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"publicacoes",True);tid=tenant(p)
 items=(b.djen or {}).get("items") if isinstance(b.djen,dict) else None
 if not isinstance(items,list):raise HTTPException(400,"Nenhuma publicação do DJEN recebida. Toque em Importar do DJEN pelo aparelho do advogado.")
 import hashlib as _hl
 with Session() as s:
  existentes=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid,module="publicacoes").all()]
  hashes={x.get("hash_djen") for x in existentes if x.get("hash_djen")}
  clis=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid,module="clientes").all()]
  procs=[rec(r) for r in s.query(Record).filter_by(tenant_id=tid,module="processos").all()]
  adv=None
  if b.advogado_id:
   ar=s.query(Record).filter_by(id=b.advogado_id,tenant_id=tid,module="advogados").first()
   if ar:adv=rec(ar)
  novas=[]
  for it in items[:200]:
   num=re.sub(r"\D","",str(it.get("numero_processo") or ""))
   fmt=f"{num[:7]}-{num[7:9]}.{num[9:13]}.{num[13]}.{num[14:16]}.{num[16:]}" if len(num)==20 else str(it.get("numero_processo") or "")
   data=str(it.get("data_disponibilizacao") or it.get("data") or "")[:10]
   texto=str(it.get("texto") or "")
   h=_hl.sha256(f"{num}|{data}|{texto[:300]}".encode()).hexdigest()
   if h in hashes:continue
   hashes.add(h)
   proc=next((x for x in procs if re.sub(r"\D","",str(x.get("numero_cnj") or ""))==num),None)
   nomes=[str(d.get("nome") or "") for d in (it.get("destinatarios") or []) if isinstance(d,dict)]
   cli=None
   if b.cliente_id:cli=next((c for c in clis if c["id"]==b.cliente_id),None)
   if not cli and proc:cli=next((c for c in clis if str(c["id"])==str(proc.get("cliente_id") or "") or c.get("nome")==proc.get("cliente")),None)
   if not cli:
    for c in clis:
     if c.get("nome") and any(c["nome"].lower() in n.lower() or n.lower() in c["nome"].lower() for n in nomes if n):cli=c;break
   d={"processo":fmt,"processo_id":proc["id"] if proc else 0,"tribunal":it.get("siglaTribunal") or "",
    "data":data,"tipo":it.get("tipoComunicacao") or "Publicação","orgao":it.get("nomeOrgao") or it.get("orgao") or "",
    "classe":it.get("nomeClasse") or "","resumo":texto[:600],"texto":texto[:8000],"status":"nova","origem":"DJEN/CNJ",
    "cliente":cli.get("nome") if cli else "","cliente_id":cli["id"] if cli else 0,
    "cliente_whatsapp":(cli.get("whatsapp") or cli.get("telefone") or "") if cli else "",
    "advogado":adv.get("nome") if adv else "","advogado_id":b.advogado_id or 0,
    "advogado_oab":adv.get("oab") if adv else "","advogado_seccional":adv.get("seccional") if adv else "",
    "hash_djen":h,"importado_em":now().isoformat()}
   r=Record(tenant_id=tid,module="publicacoes",data=json.dumps(d,ensure_ascii=False));s.add(r);s.flush();novas.append(rec(r))
  audit(s,p,"publicacoes importar DJEN",f"{len(novas)} novas de {len(items)}");s.commit()
 # push automático: aparelhos do cliente da publicação + escritório (sem cliente)
 detalhes=[];enviados=0
 if novas:
  with Session() as s:subs=s.query(PushSub).filter_by(tenant_id=tid,ativo=1).all()
  for pub in novas[:20]:
   titulo="📰 ADVOCACIA PRO — nova publicação/intimação"
   corpo=f"{pub.get('cliente') or 'Escritório'} · {pub.get('tipo') or 'Publicação'} · Processo {pub.get('processo') or '-'} · {pub.get('tribunal') or ''} {_fmt_data_br(pub.get('data'))}. Toque para abrir o quadro de publicações."
   alvo=[sub for sub in subs if not sub.cliente_id or str(sub.cliente_id)==str(pub.get("cliente_id") or "")]
   for sub in alvo:
    ok,det=_webpush_send(sub,titulo,corpo,"/?publicacoes=1");detalhes.append({"cliente":sub.cliente_nome or "escritório","publicacao_id":pub["id"],"ok":ok,"detalhe":det})
    if ok:enviados+=1
   with Session() as s2:
    s2.add(PushNotif(tenant_id=tid,cliente_id=int(pub.get("cliente_id") or 0),cliente_nome=pub.get("cliente") or "",tipo=f"publicacao:{pub['id']}"[:30],titulo=titulo,corpo=corpo,data_ref=datetime.now(FORTALEZA).date().isoformat()));s2.commit()
 return {"ok":True,"recebidas":len(items),"novas":len(novas),"items":novas,"push_enviados":enviados,"push_detalhes":detalhes,
  "aviso":f"{len(novas)} publicação(ões) nova(s) importada(s) do DJEN/CNJ para o quadro. Push automático enviado aos aparelhos cadastrados ({enviados} confirmado(s)); aparelho local/sem autorização vê o alerta piscando ao abrir o sistema."}
@app.post("/api/publicacoes/{pid}/status")
def publicacao_status(pid:int,b:dict,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"publicacoes",True);tid=tenant(p)
 with Session() as s:
  r=s.query(Record).filter_by(id=pid,tenant_id=tid,module="publicacoes").first()
  if not r:raise HTTPException(404,"Publicação não encontrada.")
  d=json.loads(r.data);d["status"]=str(b.get("status") or "lida");r.data=json.dumps(d,ensure_ascii=False);s.commit();return rec(r)

# ---- IDEIA CERT no Advocacia: link/QR p/ cliente assinar contrato + procuração ----
# Assinatura eletrônica IDEIA CERT (certificado privado IDEIA — NÃO é ICP-Brasil).
# Cliente abre no celular, confere os dados, lê os documentos e confirma com a
# digital/rosto do aparelho (WebAuthn, só chave pública guardada) ou, sem
# biometria no aparelho, com confirmação reforçada declarada. Selo HMAC do
# servidor sobre os hashes SHA-256 + auditoria. Nunca fingir ICP-Brasil.
import unicodedata as _ud
def _norm_txt(x):
 return " ".join(_ud.normalize("NFKD",str(x or "")).encode("ascii","ignore").decode().lower().split())
def _doc_hash(texto):return hashlib.sha256(str(texto or "").encode()).hexdigest()
def _qr_svg(url):
 try:
  import segno,io as _io
  buf=_io.BytesIO();segno.make(url,error="m").save(buf,kind="svg",scale=6,border=2)
  return buf.getvalue().decode()
 except Exception:return ""
def _cert_status(s,tid,advogado_id=0):
 certs=[json.loads(r.data) for r in s.query(Record).filter_by(tenant_id=tid,module="certificados").all()]
 integ=s.query(Integration).filter_by(tenant_id=tid,name="ICP-Brasil").first()
 return {"provedor":"IDEIA CERT DIGITAL (IDEIA TECNOLOGIA)",
  "tipo":"Certificado privado IDEIA — NÃO é certificado ICP-Brasil (e-CPF/e-CNPJ/A1/A3)",
  "certificados_cadastrados":len(certs),
  "icp_brasil":(integ.status if integ else "não conectado — só com credencial oficial"),
  "aviso":"Assinatura eletrônica com validação de dados, biometria do aparelho, hash SHA-256 e auditoria. Para atos que exigem ICP-Brasil, usar certificado credenciado do advogado/cliente."}
class AssinaturaCriarIn(BaseModel):cliente_id:int;contrato_id:int;procuracao_id:int;dias_validade:int=7
@app.post("/api/assinatura-ideia-cert/criar",status_code=201)
def assinatura_criar(b:AssinaturaCriarIn,request:Request,authorization:str|None=Header(None)):
 p=auth(authorization);check_module(p,"contratos",True);tid=tenant(p)
 with Session() as s:
  cli=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tid,module="clientes").first()
  con=s.query(Record).filter_by(id=b.contrato_id,tenant_id=tid,module="contratos").first()
  pro=s.query(Record).filter_by(id=b.procuracao_id,tenant_id=tid,module="documentos").first()
  if not cli:raise HTTPException(404,"Cliente não encontrado")
  if not con:raise HTTPException(404,"Contrato de honorários não encontrado")
  if not pro:raise HTTPException(404,"Procuração não encontrada")
  c=json.loads(cli.data);dc=json.loads(con.data);dp=json.loads(pro.data)
  if str(dc.get("cliente_id") or "") not in ("",str(b.cliente_id)) or str(dp.get("cliente_id") or "") not in ("",str(b.cliente_id)):
   raise HTTPException(400,"Contrato/procuração de outro cliente. Confira antes de gerar o link.")
  token=secrets.token_urlsafe(32);dias=max(1,min(int(b.dias_validade or 7),30))
  env={"cliente":c.get("nome") or "","cliente_id":b.cliente_id,"documento":c.get("documento") or "",
   "advogado":dc.get("advogado") or dp.get("advogado") or "","contrato_id":b.contrato_id,"procuracao_id":b.procuracao_id,
   "titulo_contrato":dc.get("titulo") or "Contrato de honorários","titulo_procuracao":dp.get("titulo") or "Procuração",
   "hash_contrato":_doc_hash(dc.get("conteudo")),"hash_procuracao":_doc_hash(dp.get("conteudo")),
   "status":"aguardando assinatura","token_hash":hashlib.sha256(token.encode()).hexdigest(),
   "criado_em":now().isoformat(),"expira_em":(now()+timedelta(days=dias)).isoformat(),
   "provedor":"IDEIA CERT DIGITAL","tipo_assinatura":"Eletrônica IDEIA CERT (privada, não ICP-Brasil)"}
  r=Record(tenant_id=tid,module="assinaturas",data=json.dumps(env,ensure_ascii=False));s.add(r);s.flush()
  audit(s,p,"assinatura ideia cert criar link",f"{env['cliente']} envelope {r.id}");s.commit()
  base=str(request.base_url).rstrip("/");link=f"{base}/assinar/{token}"
  return {"ok":True,"envelope_id":r.id,"link":link,"qr_svg":_qr_svg(link),"expira_em":env["expira_em"],
   "cliente":env["cliente"],"hash_contrato":env["hash_contrato"],"hash_procuracao":env["hash_procuracao"],
   "certificado":_cert_status(s,tid),
   "aviso":"Mostre o QR Code ou envie o link ao cliente. Ele confere os dados, lê contrato e procuração e assina pelo celular com a digital/rosto do aparelho. Link pessoal, válido por "+str(dias)+" dia(s)."}
def _envelope(token):
 th=hashlib.sha256(str(token or "").encode()).hexdigest()
 with Session() as s:
  for r in s.query(Record).filter_by(module="assinaturas").all():
   d=json.loads(r.data)
   if hmac.compare_digest(str(d.get("token_hash") or ""),th):return r.id,r.tenant_id,d
 raise HTTPException(404,"Link de assinatura inválido")
def _envelope_docs(tid,env):
 with Session() as s:
  con=s.query(Record).filter_by(id=env.get("contrato_id"),tenant_id=tid,module="contratos").first()
  pro=s.query(Record).filter_by(id=env.get("procuracao_id"),tenant_id=tid,module="documentos").first()
  cli=s.query(Record).filter_by(id=env.get("cliente_id"),tenant_id=tid,module="clientes").first()
  return (json.loads(cli.data) if cli else {}),(json.loads(con.data) if con else {}),(json.loads(pro.data) if pro else {})
def _cbor(data,off=0,depth=0):
 if depth>12 or off>=len(data):raise ValueError("cbor")
 first=data[off];off+=1;major,info=first>>5,first&31
 if info<24:v=info
 elif info==24:v=data[off];off+=1
 elif info==25:v=int.from_bytes(data[off:off+2],"big");off+=2
 elif info==26:v=int.from_bytes(data[off:off+4],"big");off+=4
 elif info==27:v=int.from_bytes(data[off:off+8],"big");off+=8
 else:raise ValueError("cbor")
 if major==0:return v,off
 if major==1:return -1-v,off
 if major in (2,3):
  raw=data[off:off+v]
  if len(raw)!=v:raise ValueError("cbor")
  return (raw if major==2 else raw.decode()),off+v
 if major==4:
  out=[]
  for _ in range(v):x,off=_cbor(data,off,depth+1);out.append(x)
  return out,off
 if major==5:
  out={}
  for _ in range(v):
   k,off=_cbor(data,off,depth+1);x,off=_cbor(data,off,depth+1);out[k]=x
  return out,off
 if major==7 and info in (20,21,22):return (False,True,None)[info-20],off
 raise ValueError("cbor")
def _b64d(x):return base64.urlsafe_b64decode(str(x)+"="*(-len(str(x))%4))
def _b64e(x):return base64.urlsafe_b64encode(x).decode().rstrip("=")
@app.post("/assinar/{token}/biometria/opcoes")
def assinar_biometria_opcoes(token:str,request:Request):
 rid,tid,env=_envelope(token)
 if env.get("status")=="assinado":raise HTTPException(409,"Este envelope já foi assinado.")
 host=(request.headers.get("host") or "").lower();proto=(request.headers.get("x-forwarded-proto") or request.url.scheme).split(",")[0].strip().lower()
 rp=host.split(":")[0].strip("[]")
 if proto!="https" and rp not in ("localhost","127.0.0.1"):raise HTTPException(400,"Biometria só no endereço seguro (https).")
 challenge=secrets.token_bytes(32)
 with Session() as s:
  r=s.query(Record).filter_by(id=rid).first();d=json.loads(r.data)
  d["bio_challenge"]=_b64e(challenge);d["bio_challenge_expira"]=(now()+timedelta(minutes=10)).isoformat()
  d["bio_origin"]=f"{proto}://{host}";d["bio_rp"]=rp;r.data=json.dumps(d,ensure_ascii=False);s.commit()
 return {"challenge":_b64e(challenge),"rp":{"id":rp,"name":"ADVOCACIA PRO — IDEIA CERT"},
  "user":{"id":_b64e(hashlib.sha256(str(env.get("documento") or env.get("cliente")).encode()).digest()[:16]),
  "name":env.get("documento") or env.get("cliente") or "cliente","displayName":env.get("cliente") or "Cliente"},
  "pubKeyCredParams":[{"type":"public-key","alg":-7},{"type":"public-key","alg":-257}],
  "authenticatorSelection":{"authenticatorAttachment":"platform","userVerification":"required","residentKey":"preferred"},
  "attestation":"none","timeout":120000}
def _verificar_biometria(env,cred):
 resp=(cred or {}).get("response") or {}
 raw_cd=_b64d(resp.get("clientDataJSON") or "");cd=json.loads(raw_cd.decode())
 if cd.get("type")!="webauthn.create":raise ValueError("tipo")
 if not hmac.compare_digest(_b64d(cd.get("challenge") or ""),_b64d(env.get("bio_challenge") or "")):raise ValueError("challenge")
 if cd.get("origin")!=env.get("bio_origin") or cd.get("crossOrigin") is True:raise ValueError("origem")
 att,_=_cbor(_b64d(resp.get("attestationObject") or ""))
 auth_data=att.get("authData") or b""
 if len(auth_data)<37 or not hmac.compare_digest(auth_data[:32],hashlib.sha256(str(env.get("bio_rp") or "").encode()).digest()):raise ValueError("rp")
 flags=auth_data[32]
 if not flags&0x01 or not flags&0x04 or not flags&0x40:raise ValueError("presença/verificação")
 off=37+16;clen=int.from_bytes(auth_data[off:off+2],"big");off+=2
 cred_id=auth_data[off:off+clen];off+=clen
 if not cred_id or len(cred_id)!=clen:raise ValueError("credencial")
 cose,_=_cbor(auth_data,off)
 pub={}
 if isinstance(cose,dict) and cose.get(3)==-7 and isinstance(cose.get(-2),bytes) and isinstance(cose.get(-3),bytes):
  pub={"alg":"ES256","x":_b64e(cose[-2]),"y":_b64e(cose[-3])}
 elif isinstance(cose,dict) and cose.get(3)==-257 and isinstance(cose.get(-1),bytes):
  pub={"alg":"RS256","n":_b64e(cose[-1]),"e":_b64e(cose.get(-2) or b"")}
 return {"credencial_hash":hashlib.sha256(cred_id).hexdigest(),"chave_publica":pub,
  "metodo":"Digital/rosto deste aparelho (WebAuthn, verificação da pessoa)"}
class AssinarIn(BaseModel):
 nome:str;documento:str;nascimento:str="";telefone:str="";email:str=""
 leu_contrato:bool=False;leu_procuracao:bool=False;aceite:bool=False
 biometria:dict|None=None;sem_biometria:bool=False
@app.post("/assinar/{token}/assinar")
def assinar_enviar(token:str,b:AssinarIn,request:Request):
 rid,tid,env=_envelope(token)
 if env.get("status")=="assinado":raise HTTPException(409,"Este envelope já foi assinado.")
 try:
  if datetime.fromisoformat(env["expira_em"])<now():raise HTTPException(410,"Link vencido. Peça um novo link ao advogado.")
 except HTTPException:raise
 except Exception:pass
 if not(b.leu_contrato and b.leu_procuracao and b.aceite):
  raise HTTPException(400,"Leia os documentos e marque o aceite para assinar.")
 cli,dc,dp=_envelope_docs(tid,env)
 if _doc_hash(dc.get("conteudo"))!=env.get("hash_contrato") or _doc_hash(dp.get("conteudo"))!=env.get("hash_procuracao"):
  raise HTTPException(409,"O documento mudou depois que o link foi gerado. Peça um novo link ao advogado.")
 doc_digitado=re.sub(r"\D","",b.documento);doc_cadastro=re.sub(r"\D","",str(cli.get("documento") or env.get("documento") or ""))
 if not doc_digitado or (doc_cadastro and doc_digitado!=doc_cadastro):
  raise HTTPException(400,"O CPF/CNPJ digitado não confere com o cadastro do escritório. Confira e tente de novo.")
 nome_cadastro=_norm_txt(cli.get("nome") or env.get("cliente"));nome_digitado=_norm_txt(b.nome)
 if not nome_digitado or (nome_cadastro and nome_digitado.split()[0]!=nome_cadastro.split()[0]):
  raise HTTPException(400,"O nome digitado não confere com o cadastro. Digite seu nome completo como no documento.")
 nasc_cadastro=str(cli.get("nascimento") or "")[:10]
 if nasc_cadastro and b.nascimento and b.nascimento[:10]!=nasc_cadastro:
  raise HTTPException(400,"A data de nascimento não confere com o cadastro.")
 tel=re.sub(r"\D","",b.telefone)
 if tel and len(tel) not in (10,11):raise HTTPException(400,"Digite o telefone com DDD: (99) 99999-9999.")
 if b.email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",b.email.strip()):raise HTTPException(400,"Digite um e-mail válido.")
 bio=None
 if b.biometria:
  try:bio=_verificar_biometria(env,b.biometria)
  except Exception:raise HTTPException(400,"A confirmação de digital/rosto não conferiu. Toque em assinar de novo e confirme no aparelho.")
 elif not b.sem_biometria:
  raise HTTPException(428,"Confirme com a digital ou o rosto deste aparelho para assinar. Se o aparelho não tiver, marque a confirmação sem biometria.")
 assinado_em=now().isoformat()
 selo_base="|".join([str(rid),env.get("hash_contrato") or "",env.get("hash_procuracao") or "",doc_digitado,assinado_em,(bio or {}).get("credencial_hash","sem-biometria")])
 selo=hmac.new(SECRET.encode(),("IDEIA-CERT-ADVOCACIA|"+selo_base).encode(),hashlib.sha256).hexdigest()
 with Session() as s:
  r=s.query(Record).filter_by(id=rid).first();d=json.loads(r.data)
  d.update({"status":"assinado","assinado_em":assinado_em,"assinante_nome":b.nome.strip(),
   "assinante_documento_final":doc_digitado[-4:],"telefone_confirmado":bool(tel),"email_confirmado":bool(b.email.strip()),
   "biometria":bio or {"metodo":"Confirmação reforçada sem biometria (aparelho sem digital/rosto declarado pelo cliente)"},
   "selo_ideia_cert":selo,"ip_hash":hashlib.sha256(((request.client.host if request.client else "")).encode()).hexdigest()[:16],
   "aparelho":(request.headers.get("user-agent") or "")[:200]})
  d.pop("bio_challenge",None);r.data=json.dumps(d,ensure_ascii=False)
  # completa o cadastro do cliente com o que ele confirmou (só campo vazio)
  rc=s.query(Record).filter_by(id=env.get("cliente_id"),tenant_id=tid,module="clientes").first()
  if rc:
   cd=json.loads(rc.data)
   if tel and not cd.get("telefone") and not cd.get("whatsapp"):cd["whatsapp"]=tel
   if b.email.strip() and not cd.get("email"):cd["email"]=b.email.strip().lower()
   if b.nascimento and not cd.get("nascimento"):cd["nascimento"]=b.nascimento[:10]
   rc.data=json.dumps(cd,ensure_ascii=False)
  for mod,doc_id in (("contratos",env.get("contrato_id")),("documentos",env.get("procuracao_id"))):
   rr=s.query(Record).filter_by(id=doc_id,tenant_id=tid,module=mod).first()
   if rr:
    dd=json.loads(rr.data);dd["status"]="assinado pelo cliente (IDEIA CERT)";dd["assinado_em"]=assinado_em
    dd["selo_ideia_cert"]=selo;rr.data=json.dumps(dd,ensure_ascii=False)
  s.add(Audit(tenant_id=tid,user_id=0,acao="assinatura ideia cert assinado",detalhe=f"envelope {rid} {env.get('cliente')} selo {selo[:12]}"))
  s.commit()
 return {"ok":True,"status":"assinado","assinado_em":assinado_em,"selo_ideia_cert":selo,
  "hash_contrato":env.get("hash_contrato"),"hash_procuracao":env.get("hash_procuracao"),
  "biometria":(bio or {}).get("metodo","Confirmação reforçada sem biometria"),
  "aviso":"Documentos assinados eletronicamente (IDEIA CERT, certificado privado — não ICP-Brasil). O escritório já vê a assinatura no sistema."}
@app.get("/assinar/{token}")
def assinar_pagina(token:str):
 from fastapi.responses import HTMLResponse
 import html as _h
 rid,tid,env=_envelope(token);cli,dc,dp=_envelope_docs(tid,env)
 doc=str(env.get("documento") or "");doc_mask=("***."+doc[4:7]+".***-"+doc[-2:]) if len(doc)>=11 else doc
 assinado=env.get("status")=="assinado"
 corpo=f"""
<section class=card><h2>✍️ Assinar documentos do escritório</h2>
<p><b>{_h.escape(env.get('cliente') or '')}</b> · documento {_h.escape(doc_mask)}</p>
<p class=mut>Advogado/escritório: {_h.escape(env.get('advogado') or 'advogado responsável')}</p>
<p class=mut>Assinatura eletrônica <b>IDEIA CERT DIGITAL</b> (certificado privado IDEIA — não é ICP-Brasil).
Confira seus dados, leia os documentos e confirme com a <b>digital ou o rosto deste aparelho</b>.</p>
<p class=mut>Hash do contrato: <code>{_h.escape(str(env.get('hash_contrato') or '')[:24])}…</code><br>
Hash da procuração: <code>{_h.escape(str(env.get('hash_procuracao') or '')[:24])}…</code></p></section>
<section class=card><h3>📄 {_h.escape(env.get('titulo_contrato') or 'Contrato de honorários')}</h3>
<details><summary><b>Ler o contrato de honorários</b></summary><pre>{_h.escape(str(dc.get('conteudo') or ''))}</pre></details>
<label><input type=checkbox id=leuContrato> Li o contrato de honorários</label></section>
<section class=card><h3>📄 {_h.escape(env.get('titulo_procuracao') or 'Procuração')}</h3>
<details><summary><b>Ler a procuração</b></summary><pre>{_h.escape(str(dp.get('conteudo') or ''))}</pre></details>
<label><input type=checkbox id=leuProcuracao> Li a procuração</label></section>"""
 if assinado:
  corpo+=f"<section class=card ok><h3>✅ Já assinado</h3><p>Assinado em {_h.escape(str(env.get('assinado_em') or ''))}.</p><p class=mut>Selo IDEIA CERT: <code>{_h.escape(str(env.get('selo_ideia_cert') or ''))}</code></p></section>"
 else:
  corpo+="""
<section class=card><h3>🔐 Confirme seus dados</h3>
<label>Nome completo<input id=nome autocomplete=name placeholder="Como no documento"></label>
<label>CPF/CNPJ<input id=documento inputmode=numeric placeholder="000.000.000-00"></label>
<label>Data de nascimento<input id=nascimento type=date></label>
<label>Telefone / WhatsApp<input id=telefone inputmode=tel placeholder="(99) 99999-9999"></label>
<label>E-mail<input id=email type=email autocomplete=email placeholder="voce@email.com"></label>
<label><input type=checkbox id=aceite> Aceito assinar eletronicamente os documentos acima.</label>
<label><input type=checkbox id=semBio> Meu aparelho não tem digital/rosto (confirmação reforçada sem biometria)</label>
<p><button id=btn onclick=assinar()>✍️ Assinar com digital/rosto</button></p>
<p id=msg class=mut></p></section>
<script>
const b64u=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
const ub64=s=>Uint8Array.from(atob(s.replaceAll('-','+').replaceAll('_','/')+'='.repeat((4-s.length%4)%4)),c=>c.charCodeAt(0));
async function biometria(){
 let r=await fetch(location.pathname+'/biometria/opcoes',{method:'POST'});let o=await r.json();
 if(!r.ok)throw Error(o.detail||'Biometria indisponível');
 o.challenge=ub64(o.challenge);o.user.id=ub64(o.user.id);
 let cred=await navigator.credentials.create({publicKey:o});
 return {id:cred.id,type:cred.type,response:{clientDataJSON:b64u(cred.response.clientDataJSON),attestationObject:b64u(cred.response.attestationObject)}}}
async function assinar(){btn.disabled=true;msg.textContent='Aguardando a confirmação no aparelho…';
 try{let bio=null;
  if(!semBio.checked){if(!window.PublicKeyCredential)throw Error('Este aparelho/navegador não tem digital/rosto. Marque a confirmação sem biometria.');
   bio=await biometria()}
  let r=await fetch(location.pathname+'/assinar',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({nome:nome.value,documento:documento.value,nascimento:nascimento.value,telefone:telefone.value,
   email:email.value,leu_contrato:leuContrato.checked,leu_procuracao:leuProcuracao.checked,aceite:aceite.checked,
   biometria:bio,sem_biometria:semBio.checked})});
  let d=await r.json();if(!r.ok)throw Error(d.detail||'Não foi possível assinar');
  msg.innerHTML='<b>✅ Assinado!</b> '+d.aviso+'<br>Selo IDEIA CERT: <code>'+d.selo_ideia_cert+'</code>';btn.remove();
 }catch(e){msg.textContent=e.message;btn.disabled=false}}
</script>"""
 page=f"""<!doctype html><html lang=pt-BR><head><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'><title>Assinar — ADVOCACIA PRO · IDEIA CERT</title>
<style>body{{font-family:system-ui,Arial;margin:0;background:#eef1f7;color:#16233c}}
header{{background:#0a1f44;color:#fff;padding:20px}}header b{{color:#c9a227}}main{{max-width:760px;margin:auto;padding:14px}}
.card{{background:#fff;border:1px solid #dbe2ef;border-radius:14px;padding:16px;margin:12px 0}}.ok{{border-color:#2e9e5b}}
.mut{{color:#64748f}}pre{{white-space:pre-wrap;font-family:Georgia,serif;line-height:1.55}}
label{{display:block;margin:12px 0;font-weight:600}}input:not([type=checkbox]){{width:100%;box-sizing:border-box;padding:13px;margin-top:5px;border:1px solid #c9d4e8;border-radius:9px;font-size:16px}}
input[type=checkbox]{{width:20px;height:20px;vertical-align:-4px}}button{{background:#c9a227;border:0;border-radius:10px;padding:15px 18px;font-weight:800;font-size:16px;width:100%}}
button:disabled{{opacity:.55}}code{{word-break:break-all}}</style></head><body>
<header><h1>ADVOCACIA <b>PRO</b></h1><p>IDEIA CERT DIGITAL · assinatura pelo celular</p></header>
<main>{corpo}<p class=mut>IDEIA TECNOLOGIA · Link pessoal de assinatura. Não compartilhe.</p></main></body></html>"""
 return HTMLResponse(page)
@app.get("/api/assinatura-ideia-cert/status")
def assinatura_status(authorization:str|None=Header(None)):
 p=auth(authorization);tid=tenant(p)
 with Session() as s:
  items=[]
  for r in s.query(Record).filter_by(tenant_id=tid,module="assinaturas").order_by(Record.id.desc()).limit(30).all():
   d=json.loads(r.data);d.pop("token_hash",None);d.pop("bio_challenge",None);d["id"]=r.id;items.append(d)
  return {"certificado":_cert_status(s,tid),"envelopes":items}

@app.get("/api/relatorio-cores")
def relatorio_cores(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"] not in ("Administrador","Sócio","Advogado","Cliente"):raise HTTPException(403,"Sem permissão.")
 return {"versao":VERSAO,
 "verde":["aba CONSULTA PROCESSUAL: varredura nacional DJEN/DataJud com estado selecionado, varas cível/criminal, mandado em vermelho, PDF/WhatsApp/imprimir","consultar CPF/CNPJ: DJEN/CNJ por nome + DataJud por processo + Receita CNPJ, fontes com status real","clientes consulta e central por abas","advogado OAB","certificado metadados sem senha","biblioteca modelos preenchida","execução penal","assinatura IDEIA CERT link/QR cliente contrato+procuração biometria hash auditoria","agenda moderna: cliente pela lupa, notificação do oficial de justiça, prazo de defesa, audiência no fórum ou por videoconferência com link colado e botão WhatsApp ao cliente, push na véspera clicável","permissões backend e anti-admin","isolamento tenant","MFA/backup/auditoria"],
 "amarelo":["IA externa e tribunais/DataJud/PJe/e-SAJ/eproc/Projudi/DJEN: credenciais oficiais","WhatsApp/banco/Google Calendar/ICP-Brasil: contratação/credenciais","ADMIN_PASSWORD e repositório privado: ação do proprietário","índices oficiais automáticos"],
 "vermelho":[]}
@app.middleware("http")
async def security_headers(request,call_next):
 r=await call_next(request)
 r.headers["X-Content-Type-Options"]="nosniff";r.headers["X-Frame-Options"]="SAMEORIGIN"
 r.headers["Referrer-Policy"]="same-origin";r.headers["Cache-Control"]="no-store"
 return r
