# Afazeres

Quadro de tarefas para **Zorin OS e Ubuntu**: **A fazer**, **Fazendo** e **Feito**, com
as issues abertas de todos os seus repositórios do GitHub no mesmo lugar.

## Como funciona

- **Sincronizar** busca de uma vez as issues abertas de todos os repositórios do seu usuário (inclusive as que
  chegam pelo **Relatar problema** da Central). Issue nova vira card em **A fazer**; a que foi fechada no
  GitHub vai sozinha para **Feito**; a reaberta volta para **A fazer**. Sincronizar de novo não duplica nada.
- Arraste os cards entre as colunas. Levar uma issue para **Feito** pergunta se é para **fechar no GitHub** também;
  tirar uma issue fechada de Feito pergunta se é para reabrir. Nada muda no GitHub sem você confirmar.
- **Novo gig** pode ficar só no quadro ou já **criar a issue** num repositório.
- Duplo clique edita (título, coluna, etiquetas, notas) e abre a issue no navegador.
- Em **Configurações**, escolha de quais repositórios vêm as issues (nenhum marcado = todos).

O quadro fica em `~/.config/arasaka-gigs/quadro.json` (o Âmbar já faz backup dessa pasta).

## GitHub

Usa o **GitHub CLI** (`gh`) com a sua conta: o Afazeres não guarda token nenhum. Na primeira vez:

```bash
gh auth login
```

## Instalar

Pela **Central** (Loja → Apps), ou:

```bash
./install.sh
```

Rode **sem sudo** (ele instala o `gh` se faltar). Para remover: `./uninstall.sh` (o quadro fica).

