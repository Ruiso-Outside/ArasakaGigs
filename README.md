# ARASAKA GIGS

Quadro de tarefas com o visual da Arasaka para **Zorin OS e Ubuntu**: **A fazer**, **Fazendo** e **Feito**, com
as issues abertas de todos os seus repositórios do GitHub no mesmo lugar.

## Como funciona

- **Sincronizar** busca de uma vez as issues abertas de todos os repositórios do seu usuário (inclusive as que
  chegam pelo **Relatar problema** da Arasaka Central). Issue nova vira card em **A fazer**; a que foi fechada no
  GitHub vai sozinha para **Feito**; a reaberta volta para **A fazer**. Sincronizar de novo não duplica nada.
- Arraste os cards entre as colunas. Levar uma issue para **Feito** pergunta se é para **fechar no GitHub** também;
  tirar uma issue fechada de Feito pergunta se é para reabrir. Nada muda no GitHub sem você confirmar.
- **Novo gig** pode ficar só no quadro ou já **criar a issue** num repositório.
- Duplo clique edita (título, coluna, etiquetas, notas) e abre a issue no navegador.
- Em **Configurações**, escolha de quais repositórios vêm as issues (nenhum marcado = todos).

O quadro fica em `~/.config/arasaka-gigs/quadro.json` (o Arasaka Relic já faz backup dessa pasta).

## GitHub

Usa o **GitHub CLI** (`gh`) com a sua conta: o Gigs não guarda token nenhum. Na primeira vez:

```bash
gh auth login
```

## Instalar

Pela **Arasaka Central** (Loja → Apps), ou:

```bash
./install.sh
```

Rode **sem sudo** (ele instala o `gh` se faltar). Para remover: `./uninstall.sh` (o quadro fica).

---

Arasaka é marca da CD PROJEKT RED (projeto de fã, sem fins comerciais). A fonte `cedge1` usa a licença
FontStruct Non-Commercial.

### Windows 10/11

Pela **Arasaka Central** (Loja → Apps), ou extraia o `ArasakaGigs-vX.Y.Z-windows.zip` e dê dois cliques em **`install.bat`**. O instalador instala o Python 3.12 pelo winget (se ainda não houver), cria os atalhos no Menu Iniciar e na Área de Trabalho e o comando `arasaka-gigs`. Não precisa de administrador.
Para remover: `powershell -ExecutionPolicy Bypass -File uninstall.ps1` (os seus dados são mantidos).
