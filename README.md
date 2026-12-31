# Comprimento entre Loops

Addon para Blender que define de uma vez o comprimento de todos os edges que ligam dois loops.

Feito para o Blender 5.2 LTS ou mais novo.

## Instalação

1. Nesta página, clique em **Code > Download ZIP**.
2. No Blender, abra **Edit > Preferences > Get Extensions**, clique na seta no canto superior direito e escolha **Install from Disk**.
3. Selecione o arquivo ZIP baixado.

## Como usar

O painel fica em **N > Edit > Comprimento entre Loops**, no Edit Mode.

1. Selecione o loop de cima e clique em **Definir início**. Esse loop não se move.
2. Selecione o loop de baixo, escolha o **Length** e a direção, e clique em **Aplicar Length**.

Os dois loops precisam ter a mesma quantidade de vértices e estar ligados por edges diretos.

### Direção

| Opção | O que faz |
| --- | --- |
| Automática | Edges retos e paralelos, perpendiculares ao loop inicial |
| Seguir os edges | Cada vértice continua na direção que o edge dele já tem, mantendo a inclinação |
| X, Y, Z | Edges retos no eixo global escolhido |

### Medida

Aparece quando o objeto tem escala diferente de 1.

- **Local**: igual ao Edge Length do Blender com N > Item em Local.
- **Global**: tamanho real na cena.

## Licença

GPL-3.0-or-later. Veja [LICENSE](LICENSE).
