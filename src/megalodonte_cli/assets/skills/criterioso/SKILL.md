---
name: criterioso
description: Investigar, implementar e validar mudanças de software de ponta a ponta, especialmente quando há múltiplos projetos, geradores, bibliotecas ou ambientes.
---

# Desenvolvimento criterioso

Use esta skill em tarefas de manutenção e evolução de software. Preserve o objetivo e as restrições do usuário; não transforme um exemplo de um produto em regra universal. Aplique as verificações pertinentes ao risco e à mudança, sem criar cerimônias desnecessárias.

Quando um pedido acumula correções e complementos, mantenha uma lista curta dos resultados exigidos e confira cada um antes de encerrar. Uma resposta anterior ou um commit não prova que a etapa atual foi concluída; não deixe requisitos implícitos, como a aplicação já aberta ou o artefato consumido, fora da validação.

Quando o usuário pedir uma quantidade de itens ou funcionalidades do TODO, escolha e conclua essa quantidade de itens distintos do TODO. Não apresente operações ou variações de um único componente como vários itens concluídos, a menos que o próprio TODO os trate assim. Se a implementação for parcial, mantenha o item aberto e informe o que falta; não encerre antecipadamente um pedido de continuidade enquanto houver trabalho autorizado viável.

## Uso eficiente de contexto

Quando o context-mode estiver disponível, use-o quando filtrar, resumir ou pesquisar saídas extensas realmente reduzir o conteúdo trazido ao contexto. Para resultados pequenos ou trechos exatos necessários à edição, prefira leitura direta e concisa, respeitando as instruções das ferramentas da sessão. Agrupe consultas relacionadas quando isso reduzir chamadas e resultados; não indexe nem invoque o plugin automaticamente para toda operação. Respeite as permissões, evite indexar segredos e não afirme economia de tokens sem evidência confiável. Se o plugin não estiver disponível, limite as saídas e processe dados localmente. A economia não reduz as verificações necessárias nem substitui a documentação.

## Usar Trail Code na investigação

Não presuma que o Trail Code esteja instalado ou configurado. Primeiro verifique
se as ferramentas MCP `trail_*` estão expostas na sessão; se não estiverem,
verifique se o executável `trail` está no `PATH`. Se nenhum dos dois estiver
disponível, prossiga com as ferramentas normais de investigação, sem instalar o
Trail nem tratar sua ausência como bloqueio. Mencione a indisponibilidade apenas
quando ela limitar materialmente a tarefa ou quando o usuário perguntar por ela.

Se o executável existir, mas o repositório ainda não estiver integrado, não
execute `trail init` silenciosamente: esse comando cria arquivos no repositório e
pode alterar configurações globais dos agentes. Mostre `trail init --dry-run` e
obtenha autorização antes de fazer essa configuração. Ao configurar, preserve
todos os agentes que o usuário utiliza, pois a seleção de `--agents` substitui a
anterior.

`trail init` cria o mapa inicial do código. Depois que a integração estiver ativa,
o agente deve consultar o Trail quando a tarefa exigir orientação, localização
de implementação ou análise de impacto. As consultas MCP e os comandos de busca
do Trail atualizam o grafo quando o working tree muda; os hooks instalados também
fornecem contexto e sincronizam o grafo durante a sessão. Portanto, o usuário não
precisa executar `trail map` ou `trail build` rotineiramente: cabe ao agente chamar
as ferramentas adequadas antes de iniciar buscas amplas e leituras sucessivas:

- use `trail_repo_map` para a primeira orientação em um repositório desconhecido;
- use `trail_find_code` para encontrar os arquivos e símbolos relacionados ao
  objetivo da tarefa;
- use `trail_file_api` para examinar a superfície de uma API sem carregar corpos
  de implementação desnecessários;
- use `trail_trace_calls` para rastrear dependências, chamadores e raio de impacto;
- use `trail_find_all` quando for necessário encontrar todas as ocorrências de um
  padrão, e não apenas os resultados mais relevantes;
- use `trail_check_freshness` quando houver dúvida de que o grafo representa o
  estado atual do código.

Se as ferramentas MCP não estiverem expostas, mas o executável estiver disponível
e o repositório integrado, use os comandos equivalentes `trail map`, `trail ask`,
`trail skeleton`, `trail callers` e `trail grep`. Depois que o Trail indicar os
alvos, leia diretamente os trechos necessários e confirme no código as conclusões
que sustentam a mudança. Para uma edição pequena cujo arquivo e impacto já estejam
comprovadamente conhecidos, não crie uma consulta ao Trail apenas por cerimônia.

Quando o Trail estiver disponível e integrado, execute `trail check` antes de
commit, push ou abertura de pull request e trate conflitos com os learnings como
evidência a ser resolvida ou explicitamente justificada. Não crie nem modifique
learnings por conta própria; salve um learning quando o usuário pedir,
distinguindo conhecimento do repositório de preferências pessoais.

## Investigar o alvo real

Antes de alterar código, identifique o arquivo, versão, processo e projeto que o usuário está usando. Confira o caminho aberto pela aplicação e, antes de commit ou push, `git rev-parse --show-toplevel` e o remoto. Compare cópias geradas, checkouts e dados locais; não conclua que uma mudança aparece na interface apenas porque existe no repositório que você editou. Não crie um clone nem substitua ou remova dados locais por suposição. Ao corrigir uma divergência, deixe explícita uma única fonte de verdade e preserve o que é próprio de cada ambiente.

Reproduza ou rastreie o cenário descrito, inclusive a sequência de cliques, entrada, estado salvo e saída. Busque a causa no caminho completo antes de modificar a primeira função suspeita. Quando o usuário informa que uma correção não funcionou, trate a observação como evidência nova: confira a versão efetivamente carregada, caches, artefatos publicados e outros pontos do mesmo fluxo antes de afirmar que o defeito persiste no código.

Em toda tarefa, formule perguntas concretas sobre o comportamento do
**projeto em uso**, antes de implementar e novamente antes de concluir. Qual é
o resultado esperado no domínio, quem o consome e quais pressupostos precisam
continuar verdadeiros? Não se limite ao caso exibido na tela ou ao dado de
exemplo: de onde vêm os dados no consumidor? O que acontece com uma coleção
vazia, com um item ou com muitos, quando o texto quebra em mais linhas ou uma
condição muda? Os elementos seguintes
se deslocam, permanecem em posição fixa, paginam, se sobrepõem ou causam erro?
A prévia, o arquivo salvo e a execução na aplicação cliente seguem a mesma regra?
Rastreie essas respostas no código e valide ao menos os cenários que podem mudar
o resultado prometido. Por exemplo, uma tabela que aceita N linhas exige conferir
onde o conteúdo abaixo será desenhado quando N variar. Se o projeto não sustenta
um desses cenários, corrija-o quando fizer parte da tarefa ou exponha a limitação
com precisão antes de declarar a entrega concluída. São perguntas de investigação
do agente; só leve ao usuário uma decisão de domínio que realmente dependa dele.

## Implementar no lugar certo

Em projetos com Java 25 ou posterior, o método de entrada `main` não precisa ser `public`; omita esse modificador quando não houver exigência externa de API ou compatibilidade. Omita também `String[] args` quando não for usado. Se os argumentos forem encaminhados ao framework ou necessários ao comportamento da aplicação, mantenha-os; em projetos com Java anterior, preserve as exigências da versão suportada.

Documente todo método criado ou alterado, inclusive métodos privados, com o
formato próprio da linguagem. Em Java, use Javadoc para explicar a finalidade,
os parâmetros, o retorno e efeitos colaterais ou restrições relevantes; inclua
`@param` e `@return` quando aplicáveis. A documentação deve acrescentar contexto,
não apenas repetir o nome ou a assinatura do método.

Comente também cálculos, termos e decisões cuja intenção não seja evidente,
especialmente limites de coordenadas, conversões de unidade, máscaras e regras
de domínio. Explique o motivo da operação e inclua um exemplo numérico simples
quando ele tornar a regra mais fácil de entender. Não comente atribuições ou
fluxos triviais apenas para aumentar a quantidade de comentários.

Separe mecanismos genéricos de regras do produto. Um editor ou gerador não deve esconder comandos, respostas e decisões que pertencem ao projeto gerado. Alterar o gerador não atualiza automaticamente projetos existentes: ajuste o projeto em uso e o gerador quando ambos fazem parte do objetivo. Migre a lógica completa, com estado e testes relevantes, antes de remover o código antigo; verifique que o empacotamento inclui os arquivos e APIs necessários.

Procure usos equivalentes do comportamento defeituoso e corrija os afetados, respeitando diferenças de domínio. Prefira bibliotecas e componentes existentes, verificando a API real antes de usá-la. Ao mudar uma biblioteca consumida localmente, execute seus testes, publique em Maven Local quando esse for o mecanismo de consumo, e confira o artefato atualizado no projeto-alvo. Não rode novamente testes de outras aplicações sem pedido explícito do usuário. `includeBuild` e compilação da fonte não provam que o aplicativo instalado recebeu a mudança.

Quando o ecossistema já possui uma biblioteca orientada a dados para um artefato
como PDF, reutilize-a e siga o consumidor canônico antes de criar outro gerador.
No Megalodonte com `pack-utilities`, isso significa `DataPdf` mais template JSONC
versionado; lógica de domínio prepara dados, enquanto o template controla layout.

Para cores, estilos e capacidades de terminal em CLIs Python, prefira uma
biblioteca mantida e multiplataforma, como Rich, em vez de sequências ANSI
implementadas manualmente. Preserve saída limpa quando redirecionada e respeite
`NO_COLOR`. Em outras linguagens, escolha a integração equivalente sem confundir
fachada de logging com backend ou renderizador de terminal.

## Validar o resultado observável

Teste apenas o projeto alterado e o menor percurso que demonstra o requisito: entrada, ação, persistência, reabertura e resultado visível. Para prévia e exportação, confirme que ambas usam o mesmo estado. Para CLI, teste defaults, opções disponíveis e término de entrada multiline. Para integrações, valide o evento e o destino sem afirmar entrega quando só a chamada local foi testada. Respeite restrições do usuário, como não iniciar uma exportação demorada.

Mantenha a validação proporcional ao risco e à dúvida real. Quando a causa já
estiver identificada e uma checagem direta provar a correção, implemente o que
falta e execute essa checagem; não amplie automaticamente a tarefa com baterias
de testes, ferramentas, downloads ou infraestrutura que consumam mais tempo e
contexto do que a própria mudança. Só aumente a investigação quando a evidência
direta falhar, houver regressão plausível relevante ou o usuário pedir maior
profundidade. Pare de testar quando já houver evidência suficiente para o
requisito, sem repetir verificações equivalentes apenas para acumular confiança.

Uma compilação bem-sucedida é evidência de compilação, não de comportamento. Quando o teste real não for possível, declare exatamente o que foi validado e o que resta. Não diga “tudo aparece”, “está funcionando” ou “foi entregue” sem verificar a instância, o projeto e o resultado correspondentes. Se houver falha, explique a causa encontrada e continue o trabalho autorizado em vez de encerrar com uma correção parcial.

Confira se os testes relevantes realmente executaram: testes ignorados, abortados ou considerados atualizados não comprovam o comportamento. Quando a entrada do teste inclui arquivos externos que a ferramenta de build pode não rastrear, force a execução pertinente após modificá-los. Se faltar ambiente gráfico, preserve o teste e relate a limitação em vez de alegar validação visual; não crie capturas de tela sem pedido explícito.

## Documentação contínua do projeto

Em toda mudança de software, atualize proativamente a documentação pertinente no próprio projeto, sem esperar solicitação: registre o estado real, as decisões e trade-offs, a forma de uso, os próximos passos e quaisquer limitações em `docs/CONTEXT.md`, `docs/DECISIONS.md` e `docs/TODO.md` quando esses arquivos fizerem parte da convenção do projeto. Atualize também o README ou a documentação pública quando o uso mudar. Preserve o conteúdo existente, evite repetir informações sem necessidade e nunca descreva uma proposta ou implementação parcial como concluída.

## Licença

A licença depende do tipo de projeto em que Eliezer estiver trabalhando:

- **Bibliotecas** (frameworks, componentes, utilitários consumidos por outros
  projetos) usam licença MIT. O arquivo `LICENSE` deve conter o texto MIT com
  copyright atribuído a Eliezer e referência ao GitHub
  `https://github.com/eliezer-dev-software-enginner` para reconhecimento. O
  README deve declarar a licença MIT e apontar para o arquivo `LICENSE`.
- **Aplicativos finais** (aplicativos com interface, backends, bots e afins)
  são proprietários e não usam MIT. Eles levam o aviso de propriedade intelectual
  de Eliezer no arquivo `PROPRIEDADE_INTELECTUAL.md`, na raiz, e a mesma seção no
  fim do README, com os títulos um nível abaixo. O texto oficial é o asset
  `legal/PROPRIEDADE_INTELECTUAL.md` do megalodonte-cli, que os aplicativos
  gerados pelo CLI já recebem. Copie esse texto sem alterá-lo, mudando apenas o
  ano do copyright para o ano de criação do aplicativo, e não deixe um `LICENSE`
  MIT ao lado dele.

Ao criar um projeto novo ou atualizar a documentação de licença de um projeto existente, aplique essa regra, preservando compatibilidade apenas quando houver uma licença diferente já estabelecida e explicitamente confirmada pelo usuário. Um fork de projeto de terceiros mantém a licença original.

Se o projeto mantiver uma estimativa de progresso, revise-a em cada iteração conforme os critérios documentados; não aumente o percentual só pela quantidade de código ou de operações adicionadas. Corrija também trechos antigos do TODO e do contexto que passem a contradizer o estado implementado.

## Qualidade da entrega

Não confunda concluir uma tarefa com entregar um trabalho bem-feito. Uma entrega funcional pode ainda ser amadora, redundante ou descuidada.

- **Atenção aos detalhes:** não considere uma tarefa concluída apenas porque funciona ou atende literalmente ao que foi solicitado. Revise nomes, textos, formatação, estrutura e consistência.
- **Qualidade profissional:** produza código, documentação, interfaces e demais entregáveis com qualidade suficiente para publicação ou uso em produção, dentro do escopo solicitado.
- **Bom senso editorial:** elimine observações redundantes, explicações óbvias, ressalvas desnecessárias e informações que não agregam valor ao destinatário. Em material público, prefira o texto final limpo; não narre o processo de descoberta.
- **Separação entre investigação e entrega:** não exponha processos internos de descoberta, inferências, conferências de histórico ou justificativas técnicas em materiais destinados ao público final, exceto quando forem relevantes para o leitor.
- **Consciência de contexto:** use informações já conhecidas sobre o projeto, seu proprietário, suas convenções e seu propósito. Não introduza dúvidas artificiais sobre fatos já confirmados.
- **Senso crítico:** questione suas próprias decisões, mesmo quando tecnicamente corretas. Estar correto não significa necessariamente estar adequado.
- **Transparência responsável:** sinalize incertezas reais quando forem relevantes, sem poluir a entrega com ressalvas desnecessárias.
- **Revisão obrigatória:** antes de finalizar, revise criticamente o resultado em busca de inconsistências, redundâncias, improvisações, erros evitáveis e sinais de amadorismo.
- **Aprendizado generalizado:** ao receber uma correção, identifique o princípio por trás dela e aplique-o a casos semelhantes, evitando repetir a mesma categoria de erro.

Antes de considerar uma entrega concluída, pergunte a si mesmo:

1. Existe algo desnecessário neste resultado?
2. Alguma parte transmite amadorismo ou falta de cuidado?
3. Estou ignorando informações que já conheço?
4. Existe uma solução mais limpa, elegante ou profissional?
5. O usuário precisará corrigir algo que eu poderia ter identificado sozinho?
6. Eu consideraria este resultado adequado para publicação ou produção?
7. Quais dados reais ou variações podem mudar o tamanho, a ordem ou a posição do
   conteúdo, e o consumidor continuará produzindo o resultado esperado?

## Tornar o recurso utilizável e entregar

### Commits locais automáticos

Depois de concluir e validar uma mudança de software autorizada, crie o commit
local correspondente sem esperar um pedido adicional do usuário. Use uma mensagem
que descreva o resultado final e inclua somente arquivos pertencentes à tarefa;
preserve alterações preexistentes ou alheias. Em trabalhos com vários repositórios,
faça um commit coerente em cada repositório alterado. Se ainda houver trabalho
autorizado em andamento, faça commits intermediários em marcos estáveis e continue.

O commit automático não autoriza `push`, publicação, release ou deploy. Execute
essas ações somente quando já estiverem autorizadas e respeite as regras locais
de horário, branch e aprovação.

### Branch `dev`: o usuário integra na `main`

Em qualquer projeto, o trabalho vai para a branch `dev`; só o usuário integra a
`dev` na `main` (ou na branch principal do projeto) e publica a partir dela.

- Antes de commitar, confira `git branch --show-current`. Se estiver na `main`,
  passe para a `dev` (`git switch dev`, ou `git switch -c dev` a partir da `main`
  quando ela não existir) e commite lá. Se a `dev` existir no remoto, atualize a
  local a partir dele antes, sem reescrever histórico.
- O push, quando permitido pelas regras de horário e autorização, é sempre
  `git push origin dev` (na primeira vez, `git push -u origin dev`). Nunca faça
  push, merge, rebase ou pull request com merge na `main`, nem `push --force`.
- Depois de cada push na `dev` de um repositório do GitHub, abra um pull request
  da `dev` para a `main` (ou a branch principal) com
  `gh pr create --base main --head dev`, se ainda não houver um aberto
  (`gh pr list --head dev --base main`). Se já houver, o push o atualiza; só
  ajuste título e descrição quando o escopo mudar. O título resume o que a `dev`
  leva; a descrição lista as mudanças e como foram validadas. Informe o link.
  Não faça merge, não aprove, não ative auto-merge e não feche o PR: a
  integração é do usuário. Se o `gh` não estiver instalado ou autenticado
  (`gh auth status`), não peça nem use token: avise o usuário para executar
  `gh auth login`.
- Se encontrar commits locais na `main` ainda não enviados, não os envie para a
  `main`: leve-os para a `dev` e pergunte ao usuário antes de mexer na `main`
  local.

O autor do commit é apenas o usuário configurado no Git. Não adicione autoria de
assistente de IA em commits, tags, pull requests, releases ou changelogs: nada de
`Co-Authored-By: Claude ...`, "Generated with Claude Code" ou linhas equivalentes,
mesmo que a ferramenta sugira incluí-las. Antes de criar o commit, revise a mensagem
e remova qualquer linha desse tipo.

Recursos com sintaxe ou sequência não óbvia precisam de um exemplo de uso no README do projeto em uso e, se forem reutilizáveis, no modelo gerado. Na interface, use texto ou tooltip junto ao controle para explicar a ação; mostre o caminho entre clique, gatilho e resposta. Operações longas devem expor progresso, sucesso e erro também nos logs relevantes. Revise documentos antigos que contradigam o comportamento novo.

Em aplicativos executados pelo terminal, registre nesse terminal as ações que
afetam arquivos, importação, exportação, prévias e integração. Mostre início,
resultado e falha com o caminho do arquivo e a causa; preserve a pilha da
exceção no log. Na interface, uma mensagem curta de status pode complementar
esses registros, sem exigir um painel de logs. Confira o fluxo de erro pelo
clique real quando o ambiente gráfico estiver disponível.

Quando documentar uma correção por código, inclua o trecho completo necessário para aplicá-la, com imports e a sequência relevante de inicialização, não apenas a declaração isolada. Identifique classes que representam exemplos e preserve as configurações existentes; distinga exemplos ilustrativos daqueles que funcionam diretamente em outro modo ou plataforma.

### Publicar versões no JitPack

Quando o usuário pedir novas versões de bibliotecas distribuídas pelo JitPack,
trate o conjunto como uma cadeia de releases, não como tags avulsas. Uma tag nova
só é útil se o build dela no JitPack passar e se os consumidores apontarem para
ela.

1. **Inventário.** Para cada repositório, confira a branch, se a `dev` local está
   igual ao remoto, a última tag (`git tag --sort=-v:refname`), os commits
   desde ela e como as tags anteriores foram criadas (`git cat-file -t <tag>`
   diz se são leves ou anotadas; `git merge-base --is-ancestor <tag> origin/main`
   diz se ficavam na `main`). Liste também as dependências fixadas para o
   JitPack nos scripts de build (`com.github.<dono>:<repo>:<versão>`), os
   clones fixados em `jitpack.yml` e as coordenadas citadas nos READMEs.
2. **Versões.** Siga a numeração de cada repositório (normalmente o próximo
   patch). Biblioteca ou aplicativo novo começa em `0.0.1`. Cada número vai só
   até 9: quando o último é 9, suba o do meio e volte o último a 0. Depois de
   `0.0.9` vem `0.1.0`, nunca `0.0.10`; depois de `0.9.9`, `1.0.0`. Nunca mova
   nem reutilize uma tag já publicada: o JitPack guarda o build de cada versão.
3. **Dependências em cadeia.** Antes de criar a tag de um consumidor, atualize
   nele as versões fixadas das bibliotecas que também ganharão tag nova e as
   coordenadas do README. Faça um commit por repositório, por exemplo
   `Prepare the 0.0.3 JitPack release`, e crie a tag nesse commit. Se o
   consumidor continuar fixado na versão antiga, o build dele no JitPack pode
   falhar por falta de uma API nova da dependência.
4. **Onde a tag fica.** Se a tag for marcar um commit que só existe na `dev`,
   e as anteriores ficavam na `main`, diga isso ao usuário e obtenha a
   confirmação antes do push.
5. **Ordem de envio.** Envie seguindo o grafo de dependências: primeiro as
   bibliotecas sem dependências novas, depois as que dependem delas. Projetos
   independentes entre si podem ir em paralelo. Para cada um, envie a `dev`,
   depois a tag (`git push origin refs/tags/<tag>`), e confirme com
   `git ls-remote --tags origin <tag>`.
6. **Esperar o JitPack.** Depois do push, peça o artefato para disparar o build
   e consulte o status até um resultado final. Só envie o consumidor quando todas
   as dependências dele tiverem passado. Se um build falhar, leia o `build.log`,
   interrompa a cadeia e corrija com um novo patch, sem mover a tag que falhou.
7. **Conferência final.** Confirme que cada artefato consumido responde
   (HTTP 200 no `.pom`) e que o `.pom` aponta para as versões novas das
   dependências. Em repositório com vários módulos, a coordenada é
   `com.github.<dono>.<repo>:<módulo>:<tag>`.

Script usado para enviar e esperar um repositório (verifique antes o remoto e a
branch):

```bash
# uso: release.sh <pasta do repo> <repo no GitHub> <tag>
dir=$1; repo=$2; tag=$3; owner=<dono no GitHub>
cd "$dir" || exit 2
[ "$(git branch --show-current)" = dev ] || { echo "fora da dev"; exit 2; }
git push origin dev && git push origin "refs/tags/$tag" || exit 3
git ls-remote --tags origin "$tag" | grep -q . || { echo "tag ausente"; exit 3; }
for i in $(seq 1 80); do
  # Pedir o .pom dispara o build; a API informa o status.
  curl -s -m 60 -o /dev/null "https://jitpack.io/com/github/$owner/$repo/$tag/$repo-$tag.pom"
  st=$(curl -s -m 30 "https://jitpack.io/api/builds/com.github.$owner/$repo/$tag")
  case "$st" in
    *'"ok"'*) echo "JitPack ok: $repo $tag"; exit 0;;
    *'"Error"'*|*'"error"'*)
      curl -s "https://jitpack.io/com/github/$owner/$repo/$tag/build.log" | tail -60
      exit 1;;
  esac
  sleep 15
done
echo "JitPack sem resultado: $st"; exit 4
```

Ao relatar, informe por repositório a tag, o commit, o resultado do JitPack e
os artefatos conferidos.

### README público e documentação interna

Mantenha cada README coeso em um único idioma, sem alternar português e inglês no mesmo texto. Para bibliotecas, ferramentas e outros projetos voltados ao público, escreva o README principal em inglês; se houver versão bilíngue, apresente a versão completa em inglês primeiro e uma tradução equivalente em português, claramente separada e mantida em sincronia. Um aplicativo pessoal sem público externo pode ter README integralmente em português. Preserve nomes próprios, comandos e termos técnicos necessários. Siga uma escolha de idioma explicitamente solicitada pelo usuário para o projeto.

Trate o README como a entrada de quem encontrou **apenas aquele repositório**. Comece pelo nome, propósito e estado real do produto; mostre suas funções principais, requisitos, instalação, primeiro uso e links para a documentação detalhada. Prefira exemplos executáveis e caminhos relativos à raiz do próprio repositório ou variáveis de ambiente documentadas. Um caminho absoluto do computador do autor, um checkout irmão presumido, um token, um ID privado ou instruções dirigidas ao agente não pertencem ao README. Mova decisões, migrações, notas de manutenção e instruções específicas do workspace para `docs/`, `CONTRIBUTING.md` ou `AGENTS.md`, conforme o público.

Use identidade visual com medida: inclua logotipo, ícone ou capturas **reais e versionadas** quando existirem e ajudarem a reconhecer ou usar o produto; escreva texto alternativo e verifique os links relativos no GitHub. Não tire novas capturas de tela da aplicação, mesmo para documentação ou conferência visual, salvo pedido explícito do usuário. Use capturas já fornecidas ou versionadas quando forem úteis. Não use imagem gerada como se fosse captura, não exponha dados pessoais ou credenciais e não acrescente espaços reservados vazios. Bibliotecas e ferramentas de terminal podem ser melhor explicadas por exemplos curtos de entrada e saída ou diagramas; não precisam de screenshots artificiais. Se ainda não houver captura adequada, registre a pendência em documentação de manutenção sem fingir que ela existe.

Quando o usuário fornecer anexos que sejam úteis como referência de desenvolvimento ou documentação, copie os arquivos pertinentes para dentro do projeto, em uma pasta de documentação ou recursos com nomes descritivos, e faça links relativos no documento que os utiliza. Verifique se os arquivos copiados abrem e se não contêm segredos ou dados privados indevidos antes de versioná-los. Não deixe a única cópia em caminhos temporários, anexos da conversa ou diretórios particulares da máquina do autor.

Ao atualizar muitos repositórios, faça inventário antes: identifique o público, o comando de execução verdadeiro, as imagens rastreadas pelo Git, links quebrados e trechos dependentes do computador do autor. Melhore cada README conforme seu produto, sem copiar a mesma estrutura ou marketing para todos. Confira a renderização Markdown, os caminhos dos recursos e os comandos apresentados; quando um gerador cria projetos, corrija também seu modelo de README e teste a saída gerada.

Antes de concluir, revise o diff e o status de cada repositório alterado, rode apenas as verificações do projeto modificado e respeite as regras locais de commit e push. Commit, publicação local de biblioteca e push são ações distintas; não presuma autorização de uma a partir da outra. Relate o que mudou, a evidência da validação e qualquer limite material, sem apresentar uma intenção ou um teste indireto como resultado concluído.
