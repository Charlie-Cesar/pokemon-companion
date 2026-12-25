# Pokémon Companion

App para acompanhar os jogos Pokémon enquanto você joga, em uma segunda tela. Funciona sem internet, no Windows 10 e 11.

- **Mapa** da região inteira, com itens visíveis e escondidos, TMs, presentes, Pokémon fixos e o que aparece em cada área.
- **Pokédex** dividida entre a região, a história e o pós-game, com marcação de capturado e evoluído.
- **Página de cada Pokémon** com como obter, exclusividade de versão, evolução, golpes e dicas de captura.

Prontos: **Red, Blue, Yellow, Gold, Silver, Crystal, Ruby, Sapphire, Emerald, FireRed e LeafGreen**. Os outros jogos aparecem no menu como "Em breve".

## Instalar

1. Baixe o **PokemonCompanion.zip** na [última versão](https://github.com/Charlie-Cesar/pokemon-companion/releases/latest).
2. Extraia o zip em uma pasta sua, como Documentos.
3. Abra **Abrir Pokemon Companion.bat**. Não precisa instalar mais nada.
4. Para deixar na barra de tarefas: com o app aberto, clique com o botão direito no ícone dele na barra e escolha **Fixar na barra de tarefas**.

O arquivo não tem assinatura digital, então o Windows pode mostrar um aviso na primeira vez: clique em "Mais informações" e em "Executar assim mesmo".

## Atualizações e progresso

Ao abrir, o app procura uma versão nova aqui no GitHub, baixa em segundo plano e a usa na próxima abertura. Fora isso, ele não usa a internet e não envia nada.

O progresso fica na pasta `progresso`, só no seu PC, e as atualizações não mexem nela. No menu dá para exportar e importar um backup.

## Desenvolvimento

Com Python 3.13: `Abrir.pyw` abre o app. Uma cópia com `.git` não se atualiza sozinha.

| Script | O que faz |
| --- | --- |
| `scripts/preparar_fontes.py` | baixa as fontes dos dados, nas versões usadas aqui |
| `scripts/extrair.py <jogo>` | gera `dados/<jogo>` (precisa de Pillow) |
| `scripts/verificar.py <jogo>` | confere as contagens com a fonte e os valores com a PokéAPI |
| `scripts/extrair_gb.py` e `scripts/verificar_gb.py` | o mesmo, para os jogos de Game Boy |
| `scripts/publicar.py <versão> "<texto>"` | monta os pacotes e publica |

## Fontes e direitos

Os dados vêm das decompilações da comunidade [pret](https://github.com/pret) e são conferidos com a [PokéAPI](https://pokeapi.co) e o [Serebii](https://www.serebii.net). As capas vêm do Bulbagarden Archives.

Projeto de fã, gratuito, sem ligação com Nintendo, Creatures, Game Freak ou The Pokémon Company. Pokémon, os nomes, as imagens e as capas pertencem a eles.
