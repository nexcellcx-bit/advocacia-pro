## 4.20.3 — WhatsApp desconectado por segurança
Kill-switch padrão DESLIGADO: QR/automações/envio automático não disparam (só religa com WHATSAPP_AUTOMATIC_ENABLED=1 + conexão oficial). Fila/histórico guardados e link manual wa.me mantido.

# ADVOCACIA PRO — IDEIA TECNOLOGIA
Inteligência jurídica. Gestão sem complicação.
Etapa 1 local, preview antes de publicar. Dashboard, processos CNJ, clientes, agenda/prazos, financeiro, documentos/modelos, portal do cliente por link, usuários/permissões, DEMO 14 dias sem valores, MINHA IDEIA Rafael.
Integrações DataJud/PJe/eproc/Projudi/e-SAJ/WhatsApp/banco: só credenciais oficiais, sem fingir conexão.
IA jurídica: rascunho local, revisão do advogado, sem inventar jurisprudência.
Admin inicial: admin / admin123 (trocar antes do uso real).
Publicação: criar repo privado advocacia-pro, Render free, esquema advocacia_pro.

Etapa 2 v2.0.0: menu 15 itens, dashboard gráficos, atendimentos kanban, publicações, calculadoras com memória, relatórios CSV/PDF, permissões, integrações ampliadas sem fingir.

Etapa 3.0.0: visual novo sidebar recolhível/modo escuro/pesquisa global, dashboard clicável (documentos/anexos corrigidos), central do processo com abas/linha do tempo/anexos até 5 MB, CRM kanban arrastar+converter, calculadoras com memória (juros simples e compostos corrigidos), relatórios profissionais, landing comercial.
Segurança produção: sem ADMIN_PASSWORD definida, nenhum admin com senha padrão é criado no Postgres. Defina ADMIN_PASSWORD forte e SECRET_KEY própria no Render, torne o repositório privado e troque qualquer senha padrão antiga. Nunca enviar senhas pelo chat.
Integrações/IA externa: só credenciais oficiais, status real, sem fingir.

Força-tarefa 3.1.0: ícones com nomes/mobile, portal do cliente amigável (HTML + mensagem), calculadoras rescisão/horas extras/atualização/multa/benefício/remição, MFA TOTP, backup exportar/restaurar sem duplicar, auditoria, permissões no backend, headers de segurança, painel assinantes admin.
Pendências externas: ADMIN_PASSWORD/SECRET_KEY no Render e repo privado (ação do Renilson), IA externa e integrações judiciais/WhatsApp/banco só com credenciais oficiais validadas.

4.5.0 Push e bip diário: aparelho cadastrado no banco de informações (push_subscriptions), ligado ao escritório ou ao cliente pelo botão "Push deste cliente" no cadastro/cartão do cliente; Web Push real (VAPID) + service worker + manifest; bip/vibração ao ativar/testar/resumo; resumo diário de prazos, audiências e movimentações a partir das 8h Fortaleza e conferência ao abrir o sistema (servidor gratuito pode dormir — não fingir envio). Aparelho sem PushManager fica como local e avisa ao abrir.

4.6.0 Contratação de defesa criminal na Execução penal: lupa pesquisa cliente já cadastrado (nome/CPF/telefone) e seleciona; advogado do cadastro OAB; campo da ação penal (processo CNJ, classe, tribunal/comarca/vara, crime/artigo, fase, situação do cliente) e atuação do advogado (checkboxes + texto); honorários/entrada/parcelas. Botão contratar gera e salva no banco execução + contrato de honorários (contratos) + procuração ad judicia et extra (documentos), com imprimir contrato/procuração/os dois em A4. Revisão/assinatura do advogado antes de protocolar.

4.7.0 IDEIA CERT integrado ao Advocacia: após contratar a defesa, botão "Gerar link/QR p/ cliente assinar (IDEIA CERT)" cria envelope com token (só hash guardado), QR Code gerado no servidor (segno, sem serviço externo), validade 7 dias e hashes SHA-256 do contrato de honorários e da procuração. Cliente abre /assinar/<token> no celular, lê os dois documentos, confirma nome/CPF/nascimento/telefone (99) 99999-9999/e-mail contra o cadastro (completa campos vazios do cadastro), aceita e assina com digital/rosto do aparelho (WebAuthn, verificação da pessoa, só chave pública/hash da credencial guardados; sem biometria, confirmação reforçada declarada). Selo HMAC IDEIA CERT + auditoria; contrato/procuração marcados assinados; não assina duas vezes; documento alterado invalida. Assinatura eletrônica de certificado PRIVADO IDEIA — não é ICP-Brasil; status do certificado/ICP-Brasil mostrado sem fingir.


## 4.16.0 — Anexos, editor de peça e IA Rafael

Em Processos: anexar Word/PDF e outros arquivos (até 10 MB) ao processo, editor de texto com formatação para fazer a peça, salvar/exportar Word (.docx)/imprimir PDF/texto e campo **Pesquisar/perguntar à IA Rafael**, que responde e ajuda a montar a peça (inserir no editor). Sem IA externa configurada, o Rafael local monta estrutura/minuta sem inventar jurisprudência; com chave cadastrada em Configurações → IA externa (OpenAI/compatível), usa o provedor do escritório.


## 4.16.1 — Menu lateral deslizante

No celular, arrastar o dedo da borda esquerda para a direita abre o menu lateral acompanhando o dedo; arrastar para a esquerda (ou tocar fora / no fundo escuro) fecha. Tocar num item do menu também fecha.


## 4.17.0 — PJe no cadastro do advogado

Em Advogados / OAB, seção **PJe — cadastro do advogado**: tribunal, login (sem senha), grau (1º, 2º ou ambos), endereço oficial opcional do tribunal (.jus.br), certificado A1/A3, validade e status do cadastro. O sistema alerta certificado vencido ou vencendo em até 30 dias e marca PJe nos tribunais utilizados. Senha, arquivo PFX/P12 e chave privada não são pedidos nem guardados; o acesso continua no PJe oficial do tribunal com o certificado do advogado. Na mesma tela há links oficiais dos principais tribunais (TJMA, TRF1, TRT16/PDPJ, TJPI, TJCE, TJPA, TJBA, TJDFT e TJMG, 1º/2º grau quando aplicável) que preenchem tribunal/grau/endereço e abrem o PJe, além do download oficial do PJeOffice Pro; token/cartão A3 conectado ou A1 instalado, sem login automático. Botão **Abrir PJe do tribunal** também no advogado cadastrado, na lista/central do processo, na consulta do cadastro do cliente e na aba CONSULTA PROCESSUAL, usando o PJe cadastrado do advogado por tribunal/grau e copiando o número CNJ para colar no tribunal.


## 4.18.0 — Consulta de CEP (Correios/ViaCEP)

Nos cadastros de **advogado** e **cliente**, ao digitar o CEP completo (ou tocar em **📮 Consultar CEP (Correios)**), o sistema consulta a base pública de CEPs via ViaCEP (`GET /api/cep/{cep}`, autenticado) e preenche automaticamente **endereço (logradouro + bairro), cidade e UF**, com aviso de sucesso/erro na tela. Cliente ganhou os campos Cidade e UF. CEP inválido/não encontrado é avisado sem apagar o que foi digitado; o número do imóvel continua sendo completado manualmente.

## 4.19.0 — Botão CRIE SUA IDEIA no menu (clone do DJ)

Na última parte do menu esquerdo, botão dourado **💡 CRIE SUA IDEIA** (igual ao DJ ACABAMENTOS), abrindo a conversa completa com o Rafael: escrever, falar no microfone ou anexar foto/print (＋📎 JPG/PNG/WebP até 3 MB, com prévia e remoção; validação de conteúdo no servidor). O Rafael responde na hora, faz já o ajuste individual da conta (tema/cor, só para quem pediu) e erro/bug entra como reparo automático sem autorização; mudança maior de formulário/programação aguarda o administrador Renilson autorizar e fora do sistema não faz. A tela mostra também **Minhas ideias e situação**. O botão flutuante virou **💡 CRIE SUA IDEIA** e abre a mesma tela.

## 4.20.0 — Painel administrativo gerador de link DEMO + cadastro completo

Menu **🛠️ Painel administrativo** (só administrador): gerador de link DEMO (nome, e-mail, WhatsApp (99) 99999-9999, dias de teste padrão 14) com link copiável, mensagem pronta e botão Enviar pelo WhatsApp; lista de clientes/assinantes com +14 dias e bloquear/desbloquear. O link leva convite assinado (vale 30 dias) que pré-preenche nome/e-mail/WhatsApp e os dias de teste. Cadastro do cliente (NÃO SOU CLIENTE) completo: nome, escritório, e-mail/login, WhatsApp com máscara Brasil, CEP com lupa **🔎📮 Correios** (ViaCEP, automática ao completar) preenchendo endereço/cidade/UF, senha com olhinho e **repetir senha** conferida. Entrada com **digital/rosto do aparelho** (WebAuthn platform; cadastra após o primeiro login com senha e desbloqueia a sessão salva neste aparelho) e botão **📲 Atalho na área de trabalho** (instalar PWA; instruções Android/iPhone/computador quando o navegador não oferece instalar).

## 4.20.2 — consulta CEP exige login (correção) + 4.20.1 — Rafael lê o print no CRIE SUA IDEIA (OCR no aparelho)

No chat **💡 CRIE SUA IDEIA**, ao anexar foto/print o Rafael lê o texto da imagem **no próprio aparelho** (OCR em português, Tesseract.js carregado sob demanda; bolinha "👀 Rafael está lendo seu print…") e responde pelo que está na tela: cita os trechos lidos ("👀 Li seu print…"), reconhece as telas do ADVOCACIA PRO (CONSULTA PROCESSUAL, Clientes, Processos, Agenda e prazos, Financeiro/honorários, Execução penal, PJe e login) e orienta o próximo passo. Erro legível no print entra em **reparo automático, sem autorização**. Sem texto legível (foto borrada/sem texto ou leitura indisponível no aparelho), ele diz honestamente que não conseguiu ler — não finge que viu — e o print fica guardado para o administrador Renilson ver. O texto lido (`anexo_ocr`, até 12.000 caracteres) fica guardado junto do anexo na conversa (`chat.ocr_text`).
