# Radar de Licitações: como publicar e deixar automático

O painel fica na pasta `site/`. Os dados ficam em `site/data/` e são gerados pelo `coletor/coletar.py`.
Todo dia às 03:00 o GitHub roda o coletor e publica na Netlify sozinho, mesmo com o seu PC desligado.

## Parte 1: primeiro deploy na Netlify (5 min)

1. Entre em https://app.netlify.com e faça login (ou crie a conta).
2. Vá em **Add new site → Deploy manually** e arraste a pasta `site` inteira.
3. O site entra no ar com um endereço `algo.netlify.app`. Para trocar o nome: **Site configuration → Change site name**.
4. Ainda em **Site configuration**, copie o **Site ID** e guarde.
5. Clique na sua foto → **User settings → Applications → Personal access tokens → New access token**.
   Dê um nome (ex.: `radar-github`), escolha sem expiração e copie o token. Guarde: ele só aparece uma vez.

## Parte 2: automação no GitHub (10 min)

1. Crie uma conta em https://github.com (grátis).
2. Crie um repositório novo e **público** chamado `radar-licitacoes` (público = minutos do GitHub Actions ilimitados e grátis; o token fica protegido nos Secrets).
3. Na página do repositório, clique em **uploading an existing file** e arraste **o conteúdo** da pasta `painel-licitacoes`
   (as pastas `coletor`, `site`, `.github` e os arquivos `.gitignore` e `COMO-PUBLICAR.md`).
   - Não precisa enviar `site/data` nem `coletor/cache`: o GitHub gera de novo.
   - A pasta `.github` começa com ponto e pode ficar oculta no Windows. Ative **Exibir → Itens ocultos** no Explorador de Arquivos.
4. No repositório, vá em **Settings → Secrets and variables → Actions → New repository secret** e crie dois:
   - `NETLIFY_AUTH_TOKEN` = o token da Parte 1, passo 5
   - `NETLIFY_SITE_ID` = o Site ID da Parte 1, passo 4
5. Vá em **Actions → Atualizar licitações → Run workflow** para testar na hora.
   A coleta leva de 1h30 a 3h porque o PNCP é lento. Se aparecer ✅ verde, está tudo automático.

## Se a coleta pelo GitHub falhar

O PNCP pode limitar acessos vindos de fora do Brasil. Nesse caso, a atualização roda pelo seu PC:
`atualizar.ps1` + Agendador de Tarefas do Windows (o PC precisa estar ligado no horário).

## O que é ao vivo e o que é diário

- **Mapa, lista, filtros e contagens:** atualizados 1x por dia.
- **"Ver tudo para participar"** (itens, edital, anexos): busca no PNCP na hora em que alguém abre.
