# Coleta os dados do PNCP e publica o painel na Netlify.
# Primeira vez: rode "npx netlify-cli login" e depois "npx netlify-cli link" dentro da pasta site\ (ou "init" para criar o site).
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location "$raiz\coletor"
python -u coletar.py --dias 7 *> coleta.log
Set-Location "$raiz\site"
npx --yes netlify-cli deploy --prod --dir . --message "Atualizacao $(Get-Date -Format 'dd/MM HH:mm')"
