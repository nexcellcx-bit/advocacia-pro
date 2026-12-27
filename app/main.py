"""ADVOCACIA PRO etapa 1 — IDEIA TECNOLOGIA.
Integrações judiciais/WhatsApp/bancárias só com credenciais oficiais, sem fingir.
IA jurídica gera rascunho local para revisão do advogado, sem inventar jurisprudência.
"""
import base64,hashlib,hmac,json,math,os,re,secrets,struct,threading,time,urllib.request,urllib.parse,urllib.error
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
BASE=Path(__file__).resolve().parent.parent;VERSAO="4.6.0"
DB=os.environ.get("DATABASE_URL",f"sqlite:///{BASE/'dados'/'advocacia.db'}")
for x in ("postgres://","postgresql://"):
 if DB.startswith(x):DB="postgresql+psycopg://"+DB[len(x):]
if DB.startswith("sqlite"):(BASE/"dados").mkdir(exist_ok=True)
SCHEMA=os.environ.get("DB_SCHEMA","advocacia_pro")
args={"options":f"-csearch_path={SCHEMA}"} if DB.startswith("postgresql") else {"check_same_thread":False}
engine=create_engine(DB,pool_pre_ping=True,connect_args=args);Session=sessionmaker(bind=engine);Base=declarative_base()
SECRET=os.environ.get("SECRET_KEY","dev-advocacia-pro");FERNET=Fernet(base64.urlsafe_b64encode(hashlib.sha256(SECRET.encode()).digest()))
MODULES={"processos","clientes","agenda","financeiro","documentos","modelos","atendimentos","publicacoes","movimentacoes","calculos","whatsapp","suporte","anexos","tarefas","advogados","certificados","execucao_penal","contratos","consultas"}
ROLES=["Administrador","Sócio","Advogado","Estagiário","Secretária","Financeiro","Cliente"]
INTEGRACOES=["DataJud","PJe","eproc","Projudi","e-SAJ","DJEN","Domicílio Judicial Eletrônico","Diários Oficiais","STF","STJ","WhatsApp Business","Mercado Pago","Banco/Asaas","Google Calendar","ICP-Brasil"]
def now():return datetime.now(timezone.utc)
def hp(p):
 s=secrets.token_hex(16);return s+"$"+hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex()
def cp(p,h):
 try:s,x=h.split("$");return hmac.compare_digest(x,hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),120000).hex())
 except Exception:return False
class User(Base):
 __tablename__="users";permissions=Column(Text,default="");mfa_secret_enc=Column(Text,default="");mfa_enabled=Column(Integer,default=0);id=Column(Integer,primary_key=True);username=Column(String(160),unique=True);name=Column(String(160),default="");email=Column(String(160),default="");whatsapp=Column(String(30),default="");company=Column(String(160),default="");password_hash=Column(String(200));role=Column(String(30),default="Cliente");tenant_id=Column(Integer,default=0);theme=Column(String(30),default="");trial_expires_at=Column(DateTime(timezone=True));active=Column(Integer,default=1);created_at=Column(DateTime(timezone=True),default=now)
class Record(Base):
 __tablename__="records";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);module=Column(String(40),index=True);data=Column(Text,default="{}");created_at=Column(DateTime(timezone=True),default=now);updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class Integration(Base):
 __tablename__="integrations";id=Column(Integer,primary_key=True);tenant_id=Column(Integer);name=Column(String(80));identifier=Column(String(160),default="");credentials_enc=Column(Text,default="");status=Column(String(60),default="não conectado")
class Idea(Base):
 __tablename__="ideas";id=Column(Integer,primary_key=True);user_id=Column(Integer);tenant_id=Column(Integer);texto=Column(Text);status=Column(String(30),default="pendente");created_at=Column(DateTime(timezone=True),default=now)
class Audit(Base):
 __tablename__="audit";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);user_id=Column(Integer);acao=Column(String(120));detalhe=Column(Text,default="");created_at=Column(DateTime(timezone=True),default=now)
class Chat(Base):
 __tablename__="chat";id=Column(Integer,primary_key=True);user_id=Column(Integer);sender=Column(String(20));texto=Column(Text);created_at=Column(DateTime(timezone=True),default=now)
class PushSub(Base):
 __tablename__="push_subscriptions";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);user_id=Column(Integer);cliente_id=Column(Integer,default=0);cliente_nome=Column(String(160),default="");endpoint=Column(Text);p256dh=Column(Text,default="");auth_key=Column(Text,default="");user_agent=Column(Text,default="");horario=Column(String(5),default="08:00");bip=Column(Integer,default=1);ativo=Column(Integer,default=1);ultimo_diario=Column(String(10),default="");created_at=Column(DateTime(timezone=True),default=now);updated_at=Column(DateTime(timezone=True),default=now,onupdate=now)
class PushNotif(Base):
 __tablename__="push_notificacoes";id=Column(Integer,primary_key=True);tenant_id=Column(Integer,index=True);cliente_id=Column(Integer,default=0);cliente_nome=Column(String(160),default="");tipo=Column(String(30),default="diario");titulo=Column(String(200));corpo=Column(Text,default="");data_ref=Column(String(10),default="");created_at=Column(DateTime(timezone=True),default=now)
class PushConfig(Base):
 __tablename__="push_config";id=Column(Integer,primary_key=True);private_enc=Column(Text);public_b64=Column(Text)
if DB.startswith("postgresql"):
 with engine.begin() as c:c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"'))
Base.metadata.create_all(engine)
for _col,_typ in (("permissions","TEXT DEFAULT ''"),("mfa_secret_enc","TEXT DEFAULT ''"),("mfa_enabled","INTEGER DEFAULT 0")):
 try:
  with engine.begin() as c:c.execute(text(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {_col} {_typ}" if DB.startswith("postgresql") else f"ALTER TABLE users ADD COLUMN {_col} {_typ}"))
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
class Cadastro(BaseModel):nome:str;empresa:str;email:str;whatsapp:str;senha:str;repita_senha:str;desejo:str=""
class RecordIn(BaseModel):data:dict
class IntegrationIn(BaseModel):name:str;identifier:str="";credentials:str=""
class IdeaIn(BaseModel):texto:str=Field(max_length=2000)
class ThemeIn(BaseModel):theme:str
class IaIn(BaseModel):tipo:str="minuta";assunto:str;fatos:str="";pedido:str=""
class UserIn(BaseModel):nome:str;email:str;senha:str;papel:str="Advogado"
@app.get("/health")
def health():return {"ok":True,"sistema":"ADVOCACIA PRO","versao":VERSAO}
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
  u=User(username=email,name=b.nome.strip(),email=email,whatsapp=whats,company=b.empresa.strip(),password_hash=hp(b.senha),role="Cliente",trial_expires_at=now()+timedelta(days=14))
  s.add(u);s.flush();u.tenant_id=u.id;s.add(Idea(user_id=u.id,tenant_id=u.id,texto=b.desejo.strip()));s.commit();attempts[chave].append(agora);return payload(u)
def rec(r):
 d=json.loads(r.data or "{}");d.update({"id":r.id,"module":r.module});return d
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
@app.get("/api/minha-ideia")
def chat_list(authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:return {"items":[{"sender":c.sender,"texto":c.texto,"criada_em":c.created_at.isoformat()} for c in s.query(Chat).filter_by(user_id=p["uid"]).order_by(Chat.id).all()]}
@app.post("/api/minha-ideia",status_code=201)
def chat_send(b:IdeaIn,authorization:str|None=Header(None)):
 p=auth(authorization);resp,status,cor=rafael(b.texto)
 with Session() as s:
  ideia=Idea(user_id=p["uid"],tenant_id=tenant(p),texto=b.texto,status=status);s.add(ideia)
  s.add(Chat(user_id=p["uid"],sender="cliente",texto=b.texto));s.add(Chat(user_id=p["uid"],sender="rafael",texto=resp))
  if cor:
   u=s.query(User).filter_by(id=p["uid"]).first();u.theme=cor
  s.commit();return {"resposta":resp,"status":status,"theme":cor}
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
class AnexoIn(BaseModel):processo_id:int=0;nome:str;tipo:str="application/octet-stream";conteudo_b64:str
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
@app.post("/api/anexos",status_code=201)
def anexo_criar(b:AnexoIn,authorization:str|None=Header(None)):
 p=auth(authorization)
 try:raw=base64.b64decode(b.conteudo_b64,validate=True)
 except Exception:raise HTTPException(400,"Arquivo inválido.")
 if len(raw)>5*1024*1024:raise HTTPException(400,"Arquivo maior que 5 MB.")
 if not re.search(r"\.(pdf|png|jpe?g|webp|docx?|xlsx?|txt)$",b.nome.lower()):raise HTTPException(400,"Envie PDF, imagem, Word, Excel ou texto.")
 d={"processo_id":b.processo_id,"nome":b.nome,"tipo":b.tipo,"tamanho":len(raw),"conteudo_b64":b.conteudo_b64}
 with Session() as s:
  r=Record(tenant_id=tenant(p),module="anexos",data=json.dumps(d,ensure_ascii=False));s.add(r);s.commit()
  return {"id":r.id,"nome":b.nome,"tamanho":len(raw)}
@app.get("/api/anexos/{aid}/baixar")
def anexo_baixar(aid:int,authorization:str|None=Header(None)):
 p=auth(authorization)
 with Session() as s:
  r=s.query(Record).filter_by(id=aid,tenant_id=tenant(p),module="anexos").first()
  if not r:raise HTTPException(404,"Anexo não encontrado")
  d=json.loads(r.data);raw=base64.b64decode(d["conteudo_b64"])
  return Response(raw,media_type=d.get("tipo") or "application/octet-stream",headers={"Content-Disposition":f'attachment; filename="{d.get("nome","anexo")}"'})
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
   "demo_ate":u.trial_expires_at.isoformat() if u.trial_expires_at else None,"mfa":bool(getattr(u,"mfa_enabled",0))}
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
  n=float(str(v).replace(".","").replace(",","."))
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
  return {"ok":True,"execucao_id":rex.id,"contrato_id":rcon.id,"procuracao_id":rpro.id,
   "cliente":nome,"advogado":adv_nome,"contrato":contrato,"procuracao":procuracao,
   "aviso":"Contrato e procuração salvos na ficha do cliente. Revisão e assinatura do advogado responsável antes de protocolar."}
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
def consulta_externa(doc,nome,djen_cliente=None,datajud_cliente=None):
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
 else:params["texto"]=f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}" if len(doc)==11 else doc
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
 return {"nome_buscado":nome_busca,"nome_extraido":nome_extraido if 'nome_extraido' in locals() else "","candidatos_nome":candidatos_nome if 'candidatos_nome' in locals() else [],"fontes":fontes,"processos":sorted(processos.values(),key=lambda x:x["ultima_publicacao"],reverse=True),
  "publicacoes_total":pubs_total,"mandados_publicacoes":mandados_pub,"preenchimento":preench,
  "aviso":"Consulta externa oficial: DJEN/CNJ descobre os processos pelo nome da parte e o DataJud/CNJ traz capa/movimentações pelo número. O CNJ não permite buscar por CPF/CNPJ (proteção de dados pessoais) — por isso o nome completo é necessário. Resultado é das publicações dos últimos 2 anos; ausência de publicação não prova que não existe processo."}
class ConsultaDocIn(BaseModel):documento:str;nome:str="";djen:dict|None=None;datajud:dict|None=None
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
 if not _doc_valido(doc):raise HTTPException(400,"CPF/CNPJ inválido. Confira os números antes de consultar.")
 with Session() as s:
  rows=[rec(x) for x in s.query(Record).filter_by(tenant_id=tid).all()]
  def digits(v):return re.sub(r"\D","",str(v or ""))
  cliente=next((x for x in rows if x["module"]=="clientes" and digits(x.get("documento"))==doc),None)
  nome=(cliente or {}).get("nome","") or (b.nome or "").strip()
  externo=consulta_externa(doc,nome,b.djen,b.datajud)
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
   "cliente_nome":nome,"resumo":resumo,"processos":[x.get("numero_cnj") for x in procs],
   "consultado_em":now().isoformat(),"origem":"consulta externa oficial DJEN/DataJud/CNJ + registros do escritório",
   "processos_externos":[x["numero_cnj"] for x in externo["processos"]],"publicacoes_total":externo["publicacoes_total"],
   "nome_extraido_djen":externo.get("nome_extraido",""),"candidatos_nome":externo.get("candidatos_nome",[]),
   "detalhe_processos_externos":[{"numero":x.get("numero_formatado") or x["numero_cnj"],"tribunal":x.get("tribunal",""),"classe":x.get("classe_datajud") or x.get("classe",""),"ultima_publicacao":x.get("ultima_publicacao",""),
   "orgao_julgador":x.get("orgao_julgador",""),"grau":x.get("grau",""),"assuntos":x.get("assuntos",[]),"data_ajuizamento":x.get("data_ajuizamento",""),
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
 aud=[x for x in ag if x.get("tipo")=="audiência" and h<=str(x.get("data",""))<=semana and aberto(x)]
 movs=[x for x in rows if x["module"] in ("movimentacoes","publicacoes") and do_cli(x) and str(x.get("data",""))>=ontem]
 movs=sorted(movs,key=lambda x:str(x.get("data","")),reverse=True)[:5]
 itens=[]
 for x in prazos_v[:3]:itens.append(f"⏰ Prazo vencido: {x.get('titulo') or 'prazo'} ({str(x.get('data',''))[8:10]}/{str(x.get('data',''))[5:7]})")
 for x in prazos_h[:3]:itens.append(f"⏰ Prazo próximo: {x.get('titulo') or 'prazo'} ({str(x.get('data',''))[8:10]}/{str(x.get('data',''))[5:7]}{(' '+str(x.get('hora'))) if x.get('hora') else ''})")
 for x in aud[:3]:itens.append(f"⚖️ Audiência: {x.get('titulo') or 'audiência'} ({str(x.get('data',''))[8:10]}/{str(x.get('data',''))[5:7]}{(' '+str(x.get('hora'))) if x.get('hora') else ''})")
 for x in movs[:3]:itens.append(f"📰 Movimentação: {x.get('titulo') or x.get('resumo') or 'nova movimentação'}")
 total=len(prazos_v)+len(prazos_h)+len(aud)+len(movs)
 quem=f" de {cliente_nome}" if cliente_nome else ""
 titulo=f"🔔 ADVOCACIA PRO — resumo do dia{quem}"
 corpo=(" · ".join(itens) if itens else "Sem prazos, audiências ou movimentações novas para hoje. ✅")
 return {"data":h,"titulo":titulo,"corpo":corpo,"itens":itens,"total":total,
  "prazos_vencidos":len(prazos_v),"prazos_24h":len(prazos_h),"audiencias_semana":len(aud),"movimentacoes_recentes":len(movs)}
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
   if agora.hour>=8:_enviar_diario()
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
 resultado=_enviar_diario(tid=tid,forcar=b.forcar);nome=""
 if b.cliente_id:
  with Session() as s:
   cli=s.query(Record).filter_by(id=b.cliente_id,tenant_id=tid,module="clientes").first()
   if cli:nome=json.loads(cli.data).get("nome") or ""
 resumo=_resumo_diario(tid,b.cliente_id,nome)
 return {**resultado,"resumo":resumo,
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

@app.get("/api/relatorio-cores")
def relatorio_cores(authorization:str|None=Header(None)):
 p=auth(authorization)
 if p["role"] not in ("Administrador","Sócio","Advogado","Cliente"):raise HTTPException(403,"Sem permissão.")
 return {"versao":VERSAO,
 "verde":["consultar CPF/CNPJ: DJEN/CNJ por nome + DataJud por processo + Receita CNPJ, fontes com status real","clientes consulta e central por abas","advogado OAB","certificado metadados sem senha","biblioteca modelos preenchida","execução penal","agenda novo compromisso","permissões backend e anti-admin","isolamento tenant","MFA/backup/auditoria"],
 "amarelo":["IA externa e tribunais/DataJud/PJe/e-SAJ/eproc/Projudi/DJEN: credenciais oficiais","WhatsApp/banco/Google Calendar/ICP-Brasil: contratação/credenciais","ADMIN_PASSWORD e repositório privado: ação do proprietário","índices oficiais automáticos"],
 "vermelho":[]}
@app.middleware("http")
async def security_headers(request,call_next):
 r=await call_next(request)
 r.headers["X-Content-Type-Options"]="nosniff";r.headers["X-Frame-Options"]="SAMEORIGIN"
 r.headers["Referrer-Policy"]="same-origin";r.headers["Cache-Control"]="no-store"
 return r
