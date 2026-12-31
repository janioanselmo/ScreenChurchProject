# ScreenChurch Project

Software de projeção para igrejas em **Python + PyQt5 + VLC**, com layouts dinâmicos, partes configuráveis, mídia por parte, letras, Bíblia importável por JSON, temas e fluxo seguro **Prévia → Ao vivo**.

> Histórico completo de versões: [`CHANGELOG.md`](./CHANGELOG.md)
> Full release history: [`CHANGELOG.md`](./CHANGELOG.md)

---

## 🇧🇷 PT-BR

### Pré-requisitos

```text
Python 3.11, 3.12 ou 3.13 64-bit
VLC Media Player 64-bit
Inno Setup 6   (apenas para gerar o instalador)
```

### Instalação

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> Mantenha `PyInstaller>=6.15.0,<7.0` ao usar Python 3.13.

### Execução

```bash
python screenChurch.py
```

### Build Windows

Somente o executável:

```powershell
.\build_windows.ps1
```

Saída: `dist\ScreenChurch\ScreenChurch.exe`.

Executável + instalador Inno Setup:

```powershell
.\build_installer_windows.ps1
```

Ou duplo clique em `build_installer_windows.bat`. Saída do instalador: `installer\Output\ScreenChurch_Setup_v<versão>.exe`. O número vem só do arquivo `VERSION`.

O instalador pronto fica nas [Releases](https://github.com/janioanselmo/ScreenChurchProject/releases), não no repositório.

O instalador coloca o programa em `%LOCALAPPDATA%\Programs\ScreenChurch` . O programa cria os dados em `Documents\ScreenChurchData`, dentro da pasta do usuário, na primeira abertura. O **VLC 64-bit não é empacotado** — o instalador avisa se ele não estiver presente.

### Arquitetura

#### Pasta de dados (ScreenChurchData)

O programa procura dados nesta ordem:

1. Variável de ambiente `SCREENCHURCH_DATA_DIR` (perfil separado: as configurações também ficam nela, em `config/settings.ini`)
2. `ScreenChurchData/` ao lado dos `.py` (modo portátil)
3. `Documents/ScreenChurchData` na pasta do usuário (não a do OneDrive)

Estrutura criada automaticamente:

```text
ScreenChurchData/
├── config/        projection_layout_presets.json
├── database/      screenchurch.db (SQLite)
├── bibles/        *.json — formato damarals ou nativo
├── songs/         *.txt ou *.json
├── themes/        *.json
├── media/
│   ├── images/    .png .jpg .jpeg .bmp .gif
│   ├── videos/    .mp4 .avi .mov .wmv .mkv .flv
│   └── backgrounds/{images,videos}
├── services/      cultos *.screenchurch.json
├── exports/       presets, songs, services
├── backups/       backups ZIP da pasta
└── logs/          crash.log
```

#### O que vai pro SQLite vs pasta

SQLite (`database/screenchurch.db`): biblioteca de mídias (índice), itens ocultos, músicas e slides, índice das Bíblias.

Pastas: vídeos, imagens, fundos, Bíblias JSON, cultos, temas.

#### Estrutura do código

```text
app.py                         inicializa o QApplication
screenChurch.py                ponto de entrada
main_window.py                 janela principal e fluxo geral
bible_dialogs.py / library     Bíblia (janelas + biblioteca/busca)
song_dialogs.py / library      Músicas (editor + biblioteca/projeção)
data_storage.py                ScreenChurchData, SQLite, backups
media_widget.py                painel de imagem/vídeo/texto/camadas
layers.py                      camadas: mistura dos vídeos e do texto
text_style.py                  desenho dos textos: tamanho, contorno, sombra, moldura
themes.py                      temas das letras e da Bíblia
pictures.py                    passagem suave, imagens sem faixas pretas, miniaturas
layers_dialog.py               escolha das camadas de uma parte
projection_window.py           janela real de projeção
projection_settings_dialog.py  configuração de partes/layouts
preview_dialog.py              pré-visualização simples
error_handler.py               excepthook global + logging
background_tasks.py            cópia de arquivos grandes em thread
constants.py                   constantes globais
```

### Bíblia em JSON

Aceita dois formatos:

1. **damarals/biblias** (lista de livros com `abbrev` e `chapters`).
2. **Nativo do ScreenChurch** (`version`, `books[].chapters[].verses[]`).

Mapeamento automático das siglas: `ACF`, `ARA`, `ARC`, `AS21`, `JFAA`, `KJA`, `KJF`, `NAA`, `NBV`, `NTLH`, `NVI`, `NVT`, `TB`.

Coloque os `.json` em `ScreenChurchData/bibles/` e use **Arquivo → Atualizar biblioteca**. Traduções podem ser protegidas por direitos autorais — use apenas versões autorizadas. O repositório não traz nenhuma.

### Músicas

Coloque `.txt` ou `.json` em `ScreenChurchData/songs/` e use **Arquivo → Atualizar biblioteca**.

No editor:
- Linha em branco = novo slide.
- Primeiro slide = título + autor; demais = letra.
- Caixa, alinhamento, fonte, cor, caixa de texto e fundo (por música ou por slide) são persistidos no SQLite.
- O vídeo de fundo repete sem parar e continua tocando ao trocar de slide. Precisa do VLC.
- Salvar ou importar uma música com título já cadastrado pergunta antes de substituir a anterior.
- Nos `.txt`, as linhas iniciais `Título:`, `Artista:`, `Autor:`, `Tom:`, `BPM:` etc. são lidas como dados, mesmo vazias.

**Temas e molduras** (Aparência → Temas e molduras das letras): fonte, tamanho, cores, contorno, sombra, moldura (caixa, faixa por linha ou faixa de lado a lado, com borda, cantos redondos e transparência), posição e fundo. *Usar em todas as músicas* e *Usar na Bíblia* definem o tema padrão; cada música pode ter outro. O botão *Holyrics* dessa janela traz os temas de lá, com um token com a permissão `GetThemes`.

- A letra usa o tamanho do tema e diminui sozinha quando não cabe. O título e o número do slide só aparecem para o operador.
- Versículo que ficaria pequeno demais é dividido em partes, e as setas passam por elas antes do próximo.

**Importar do Holyrics** (Letras → Importar do Holyrics): com o Holyrics aberto, ligue nele o *API Server* (Arquivo → Configurações) e crie um token com as permissões `GetSongs` e `GetThemes`. As músicas entram com a ordem dos slides; as já cadastradas não mudam, e nada muda no Holyrics. Os temas vêm junto. O token não é guardado. Fundos, áudios e Bíblias não vêm. Confira se você pode usar cada letra.

**Pesquisa online** (Letras → Pesquisar músicas online): busca por título/artista/letra, carrega no editor (duplo clique ou ⬇ Carregar). Botão 📋 Colar área de transferência tem proteção contra colar caminhos/URLs/logs.

### Operação

| Conceito | Função |
|---|---|
| **Projeção** | Abre/fecha a janela do telão. |
| **Parte** | Uma divisão da saída (Parte 1, 2, 3…). |
| **Destino** | Parte que receberá mídia/letra/Bíblia. |
| **Prévia** | Carrega no painel do operador sem ir ao telão. |
| **Ao vivo** | Conteúdo na saída real. |

Fluxo rápido:

1. Ligar o projetor e clicar em **🔍 Detectar**: escolhe o telão e ajusta as partes à resolução dele. **🎯 Testar** mostra borda, número e tamanho de cada parte na parede.
2. Dividir o telão com **➕/➖ Parte** ou aplicar um layout.
3. Em Mídias/Letras/Bíblia/Culto, definir destino.
4. 👁 prepara a prévia. **▶ Projetar** (F5) abre o telão com todas as prévias.
5. Com o telão aberto, **⬆ Enviar ao telão** (Ctrl+Enter) mostra a nova prévia ao público. Antes disso o telão não muda.

Regras importantes:
- **Só se ouve o que está no telão.** Com o mesmo vídeo na prévia e no telão, o som sai da prévia. Ao preparar outro conteúdo, o vídeo do telão continua com o próprio som e a prévia fica muda até ser enviada.
- **Tamanho do telão**: as partes ocupam sempre o monitor inteiro, em proporção, em qualquer resolução. Para tamanhos fixos em pixels (painel de LED), desmarque a opção em **⚙ Tamanhos**.
- **Lista de imagens no telão** continua avançando sozinha. Se outro conteúdo for preparado na mesma parte, ela para na imagem atual.
- **Blackout por parte** oculta sem pausar/reiniciar vídeo e continua ligado ao trocar conteúdo, mudar item da lista ou usar as setas. Sai pelo próprio botão, por **▶ Projetar** ou por duplo clique em slide/versículo. **F8**: com alguma parte visível, escurece todas; com todas escuras, mostra todas. **Limpar** não acende o telão.
- **Intervalo de versículos** (`João 3:16-18` ou seleção com Shift/Ctrl) vai inteiro ao telão; a seta para frente segue do último versículo.
- **Projetor desligado**: o telão fecha, o layout é mantido e volta a valer quando o projetor reaparecer. O programa não projeta no monitor do operador por engano.
- **🗐 Camadas**: dois vídeos ao mesmo tempo na mesma parte, com texto por cima. Escolhe-se a ordem e a opacidade de cada vídeo. A mistura é feita uma só vez, no tamanho real, e a mesma imagem aparece na prévia e no telão. Precisa do VLC; os vídeos tocam sem som. Mudar as camadas prepara uma nova prévia: o telão só muda ao enviar. Partes sem camadas funcionam como antes.
- **Letras e Bíblia sobre os vídeos**: em uma parte com camadas, o slide ou versículo entra por cima dos vídeos, que continuam tocando. As setas avançam e voltam como na projeção comum. **👁 Prévia** só prepara; dois cliques projetam. Se os vídeos da prévia ainda não foram enviados, eles esperam: o texto entra sobre o que o público já vê. O fundo próprio da letra ou da Bíblia não aparece, porque os vídeos são o fundo. Para voltar ao texto comum, use **🗑 Limpar** na parte e projete de novo.
- **Remover da biblioteca** (mídia ou música) nunca apaga o arquivo do disco. O item fica oculto, também ao reabrir o programa, mesmo com o arquivo dentro de `ScreenChurchData/`. Para trazê-lo de volta, adicione-o de novo.
- **Backup** não inclui a pasta `backups/` e pode ser cancelado.
- **Duplo clique em slide/versículo** projeta diretamente e ativa navegação por setas no que está ao vivo.

### Atalhos

```text
F5/F11      Abrir/fechar o telão
Ctrl+Enter  Enviar a parte selecionada ao telão
F8          Blackout do telão inteiro
Esc         No telão: fecha a projeção
Ctrl+B      Abrir Bíblia
←/→ ↑/↓     Navegar letra/Bíblia ao vivo
Esc         Na busca rápida: fecha/cancela
Ctrl+,      Ajustes de layout/partes
Alt+1..9    Selecionar parte
Ctrl+S      Salvar culto
Ctrl+O      Abrir culto
```

### Mídia recomendada

```text
Imagem: .png .jpg .jpeg .bmp .gif
Vídeo:  .mp4 .avi .mov .wmv .mkv .flv
Recomendado: MP4 com H.264 + AAC
```

Reprodução usa **VLC 64-bit** como backend principal.

### Solução de problemas

#### O programa fechou ao carregar um vídeo

Desde a v57, qualquer crash não tratado é registrado em:

```text
ScreenChurchData/logs/crash.log
```

Abra esse arquivo para ver o traceback. Causas comuns: arquivo corrompido, codec não suportado, VLC 64-bit ausente, disco cheio durante a cópia.

#### Crash durante cópia para a biblioteca

Arquivos ≥ 50 MB são copiados em thread separada com diálogo de progresso cancelável. Verifique se há espaço em disco e se o antivírus não está bloqueando o destino em `ScreenChurchData/media/`.

#### Vídeo abre só com áudio (tela preta)

Confirme que o VLC 64-bit está instalado. Em alguns drivers Windows + DirectX, a primeira projeção precisa de Stop→Play; o ScreenChurch faz isso automaticamente na maioria dos casos.

### Licença

- **Código próprio** (este repositório): **MIT**, em [`LICENSE`](./LICENSE).
- **Programa distribuído** (executável e instalador): **GNU GPLv3**, porque leva o PyQt5, que é GPLv3. Pode ser usado, copiado, alterado e redistribuído nos termos dela, sem garantia.
- Textos das licenças e lista do que vai no programa: [`licenses/`](./licenses/README.txt); no programa instalado, na pasta `licenses`.
- O VLC não acompanha o programa. Vídeos, músicas e traduções da Bíblia também não.

---

## 🇺🇸 English

### Prerequisites

```text
Python 3.11, 3.12 or 3.13 64-bit
VLC Media Player 64-bit
Inno Setup 6   (installer build only)
```

### Installation

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> Keep `PyInstaller>=6.15.0,<7.0` when using Python 3.13.

### Run

```bash
python screenChurch.py
```

### Windows build

Executable only:

```powershell
.\build_windows.ps1
```

Output: `dist\ScreenChurch\ScreenChurch.exe`.

Executable + Inno Setup installer:

```powershell
.\build_installer_windows.ps1
```

Or double-click `build_installer_windows.bat`. Installer output: `installer\Output\ScreenChurch_Setup_v<version>.exe`. The number comes only from the `VERSION` file.

The ready installer is in the [Releases](https://github.com/janioanselmo/ScreenChurchProject/releases), not in the repository.

The installer puts the program in `%LOCALAPPDATA%\Programs\ScreenChurch` . The program creates its data in `Documents\ScreenChurchData`, inside the user folder, on first start. **VLC 64-bit is not bundled** — the installer warns if it is missing.

### Architecture

#### Data folder (ScreenChurchData)

Search order:

1. `SCREENCHURCH_DATA_DIR` environment variable (separate profile: the settings stay in it too, in `config/settings.ini`)
2. `ScreenChurchData/` next to the `.py` files (portable mode)
3. `Documents/ScreenChurchData` in the user folder (not the OneDrive one)

The folder layout matches the PT-BR section above. Logs (including `crash.log`) live under `ScreenChurchData/logs/`.

#### What goes into SQLite vs. files

SQLite (`database/screenchurch.db`): media library index, hidden items, songs and slides, Bible index.

Folders: videos, images, backgrounds, Bible JSON files, services, themes.

### Bible JSON

Two formats accepted: **damarals/biblias** and the native ScreenChurch format. Automatic abbreviation mapping for ACF, ARA, ARC, AS21, JFAA, KJA, KJF, NAA, NBV, NTLH, NVI, NVT, TB. Drop `.json` files into `ScreenChurchData/bibles/` and use **File → Refresh library**. Some translations are copyrighted — use only authorized versions. The repository ships none.

### Songs

Place `.txt` or `.json` in `ScreenChurchData/songs/` and use **File → Refresh library**.

In the editor: blank line = new slide, first slide = title + author, the rest = lyrics. Case, alignment, font, color, text-box and backgrounds (per song or per slide) are persisted in SQLite.

The background video repeats and goes on playing from one slide to the next. It needs VLC.
Saving or importing a song whose title already exists asks before replacing the previous one. In `.txt` files, the first lines `Título:`, `Artista:`, `Autor:`, `Tom:`, `BPM:` etc. are read as metadata, even when empty.

**Themes and frames** (Aparência → Temas e molduras das letras): font, size, colors, outline, shadow, frame (box, band on each line or band from side to side, with border, round corners and transparency), position and background. *Usar em todas as músicas* and *Usar na Bíblia* set the default theme; each song may have another. The *Holyrics* button there brings its themes, with a token with the `GetThemes` permission.

- Lyrics use the size of the theme and shrink by themselves when they do not fit. Only the operator sees the title and the slide number.
- A verse that would get too small is split into parts, and the arrows go through them before the next verse.

**Import from Holyrics** (Letras → Importar do Holyrics): with Holyrics open, turn on its *API Server* (File → Settings) and create a token with the `GetSongs` and `GetThemes` permissions. Songs come with their slide order; the ones already registered are kept, and nothing changes in Holyrics. Themes come along. The token is not stored. Backgrounds, audio and Bibles are not imported. Make sure you may use each song.

**Online search** (Lyrics → Search songs online): query by title/artist/lyrics, load into the editor (double-click or ⬇ Load). The 📋 paste-clipboard button blocks file paths, URLs and logs from being imported as lyrics.

### Operation

| Concept | Meaning |
|---|---|
| **Projection** | Opens/closes the output window. |
| **Part** | An output division (Part 1, 2, 3…). |
| **Target** | The part that receives media/lyrics/Bible. |
| **Preview** | Loads content into the operator panel only. |
| **Live** | What is shown on the real output. |

Fast workflow:

1. Turn the projector on and click **🔍 Detectar**: it selects the output and fits the parts to its resolution. **🎯 Testar** shows the border, number and size of each part on the wall.
2. Split the output with **➕/➖ Parte** or apply a layout.
3. In Media/Lyrics/Bible/Service, pick the target.
4. 👁 prepares the preview. **▶ Projetar** (F5) opens the output with every preview.
5. While the output is open, **⬆ Enviar ao telão** (Ctrl+Enter) shows the new preview to the audience. Until then the output does not change.

Important rules:
- **Only what is on the output is heard.** With the same video in preview and output, the sound comes from the preview. While other content is being prepared, the output video keeps its own sound and the preview is silent until sent.
- **Output size**: the parts always fill the whole monitor, proportionally, at any resolution. For fixed pixel sizes (LED wall), clear the option in **⚙ Tamanhos**.
- **An image list on the output** keeps advancing by itself. If other content is prepared in the same part, it stays on the current image.
- **Per-part Blackout** hides without pausing/restarting video and stays on when content, playlist item or slide (arrow keys) changes. It is removed by its own button, by **▶ Project** or by double-clicking a slide/verse. **F8**: with any part visible, darkens all of them; with all dark, shows them. **Clear** does not light up the output.
- **Verse ranges** (`João 3:16-18` or Shift/Ctrl selection) are projected whole; the forward arrow continues after the last verse.
- **Projector unplugged**: the output closes, the layout is kept and applies again when the projector is back. The program never projects over the operator's monitor by mistake.
- **🗐 Camadas** (layers): two videos at the same time in one part, with text over them. The order and the opacity of each video can be chosen. They are mixed only once, at the real size, and the same picture is shown in the preview and on the output. It needs VLC; the videos play without sound. Changing the layers prepares a new preview: the output only changes when it is sent. Parts without layers work as before.
- **Lyrics and Bible over the videos**: in a part with layers, the slide or verse goes over the videos, which keep playing. The arrow keys go forward and back as in the normal projection. **👁 Prévia** (preview) only prepares; a double click projects. If the videos in the preview were not sent yet, they wait: the text goes over what the audience already sees. The background of the song or Bible is not shown, because the videos are the background. To go back to plain text, use **🗑 Limpar** (clear) on the part and project again.
- **Removing from the library** (media or song) never deletes the file from the disk. The item stays hidden, also after reopening the program, even with the file inside `ScreenChurchData/`. To bring it back, add it again.
- **Backup** leaves out the `backups/` folder and can be cancelled.
- **Double-clicking a slide/verse** auto-projects and enables arrow-key navigation on live content.

### Shortcuts

```text
F5/F11      Open/close the output
Ctrl+Enter  Send the selected part to the output
F8          Blackout of the whole output
Esc         On the output: closes the projection
Ctrl+B      Open Bible
←/→ ↑/↓     Navigate live lyrics/Bible
Esc         In quick search: close/cancel
Ctrl+,      Layout/part settings
Alt+1..9    Select part
Ctrl+S      Save service
Ctrl+O      Open service
```

### Media formats

```text
Images: .png .jpg .jpeg .bmp .gif
Videos: .mp4 .avi .mov .wmv .mkv .flv
Recommended: MP4 with H.264 + AAC
```

Playback uses **VLC 64-bit** as the main backend.

### Troubleshooting

#### The program closed while loading a video

Since v57, any unhandled crash is logged at:

```text
ScreenChurchData/logs/crash.log
```

Open that file to see the traceback. Common causes: corrupted file, unsupported codec, missing VLC 64-bit, full disk during the copy.

#### Crash during copy to the library

Files ≥ 50 MB are copied on a separate thread with a cancellable progress dialog. Check disk space and antivirus settings against `ScreenChurchData/media/`.

#### Video plays only audio (black screen)

Make sure VLC 64-bit is installed. With some Windows + DirectX drivers, the first projection needs a Stop→Play cycle; ScreenChurch performs that internally in most cases.

### License

- **Own code** (this repository): **MIT**, in [`LICENSE`](./LICENSE).
- **Distributed program** (executable and installer): **GNU GPLv3**, because it carries PyQt5, which is GPLv3. It may be used, copied, changed and redistributed under those terms, with no warranty.
- License texts and the list of what the program carries: [`licenses/`](./licenses/README.txt); in the installed program, the `licenses` folder.
- VLC is not bundled. Neither are videos, songs or Bible translations.
