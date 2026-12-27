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
