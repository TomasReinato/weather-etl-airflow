## Primeiro: escrever pq a opção 4 e não as outras:
>Pelo que eu entendi a primeira é ruim pq não teria uma solução efetiva para a duplicação , eu só impediria que essa duplicação apareceria na leitura da tabela.  
>A segunda pelo que eu entendi ela não garante a seugrança de que as operações seram feitas de forma atômica, se o segundo SELECT acontece antes do primeiro INSERT pode acorrer um INSERT duplo, sem contar no peso de ter que ler a tabela inteira, com a constraint isso pode ser impedido pois o segundo INSERT não aconteceria pois a constrait já existiria apesar de ser um solução simples.  
>A terceira seria matar um formiga com uma bazuca já que estamos importando uma linha por vez não teria por que usar uma solução tão robusta que olharia para partições e tudo mais além de reescrever as informações podendo assim fazer com aconteçam perdas de informações passadas se o Delete e o INSERT estiverem em ações diferentes uma pessoa pode ver a tabela vazia entre uma ação e outra.  
>E a quarta apesar de ser mais trabalhosa ela vai dar mais efetividade para assegurar que não há duplicidade pois vamos olhar para um PK e se ela já existir não vamos adicionar.  
## DO NOTHING vs DO UPDATE
> São termos utilizados para indicar ao banco o que fazer quando der um conflito , quando utilizamos o DO NOTHING ele ignora o novo regfistro e mantêm o antigo , o DO UPDATE faz o update do registro com a nova informação, a ADR escolheu o DO NOTHING pois as coletas de API devem ser dados imutáveis portanto vamos garantir que o passado não mude. o DO UPDATE seria utilizado em caso de necessidade de corrigir um dado já registrado antes.
## to_sql com if_exists = 'append'
   > Hipotese que eu tinha: 
   >      a linha falha mas pode não retornar um erro e ai como as outras linhas entram o erro pode passar desapercebido    
   >Testando a hipótese:   
   > - Testando em um banco aqui local , percebi que  aparece um erro  DatabaseError , com uma mensagem de falha de execução, erro de Integridade do pymysql, indicando A duplicidade da key 3 , os parametros que ele me retorna são os valores que tentei add  [{'id_pedido': 3, 'valor': 1}, {'id_pedido': 14, 'valor': 2}, {'id_pedido': 4, 'valor': 3}]. A lista que eu tinha escrito era o retorno do select do meu banco e não tem nada haver com o erro.  
   > - Ele da erro direto. Ele não serve pois vai dar erro em alguma tentativa e cada retry vai falhar sempre do mesmo jeito, nada será adicionado caso o chunksize esteja default ou caso não esteja caso a key duplicada seja a primeira a ser adicionada no lote.  
   >- O pior caso para a idempotência é o chunksize  com algum valor pois ele pode adicionar de forma parcial os dados e isso deixar a tabela em um estado em que falte informações e o erro não seja identificado.  
   >- No e.__cause__ IntegrityError('(pymysql.err.IntegrityError) (1062, "Duplicate entry \'3\' for key \'pedidos.PRIMARY\'")') , imprimindo o e.module ele mostra que o erro é do Pandas, aparentemente o e.__cause__.__cause__ não mudou o retorno da causa pq o SQLAlchemy já manda o texto do driver

>## Sobre a questão 2 da ADR:
> - A ideia é de usar o Python para criar um tabela temporária e a partir dessa tabela já dentro do banco passar o insert com o On COnflict matendo tudo em SQL sem a necessidade de criar funções para adaptar o to_sql que faz só insert simples;

>## Sobre a questão 3 da ADR:
> - Ta aqui o erro vai aparecer na hora p ter as linhas duplicadas , é testei e deu erro direto, negócio é remover as duplicadas antes de fazer uma nova carge , tomando cuidado para não perder nenhum informação com backup e verificando o número de linhas.

>## Sobre a questão 4 da ADR:
> - A linha será rejeitada quando vir com a PK null , é melhor falhar com barulho do que deixar entrar pois para deixar entrar ou teremos ids nulos e isso impactaria em analises futura , com o alarme alguém olha e corrige. A idempotência garante segurança para lidar com esses casos 

>## Sobre a questão 5 da ADR:
> - Se o erro passar em branco sem gerar um aviso , qualquer problemas que tivermos com a api , ela estar ofra do ar, mudanças no formato da resposta , key expirada podem passar desapercebida por nós.
> - Hoje a Dag vai tentar uma vez só pq como vai dar erro e ele é silencioso o Airflow não vai entender como task falha e vai seguir em frente. 
