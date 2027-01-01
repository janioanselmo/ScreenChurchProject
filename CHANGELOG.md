# Changelog

Histórico de versões do ScreenChurch.
ScreenChurch release history.

Formato: [Keep a Changelog](https://keepachangelog.com/), milestones v40 → v57.

---

## [1.4.1] — 2026-12-31 — Blackout e sessão / Blackout and session

### 🇧🇷 PT-BR
- **F8 depois de um slide mostrado no escuro**: volta a escurecer todas as partes. **Limpar** ou criar uma parte não acende mais o telão.
- **Importar sessão**: se o arquivo escolhido não é uma sessão, a atual continua como estava.

### 🇺🇸 English
- **F8 after a slide shown in blackout**: darkens every part again. **Clear** or a new part no longer lights up the output.
- **Importing a session**: if the chosen file is not a session, the current one stays as it was.

---

## [1.4.0] — 2026-12-29 — Temas e molduras / Themes and frames

### 🇧🇷 PT-BR
- **Letra maior**: ocupa a tela, com contorno e sombra, e diminui sozinha quando o texto não cabe. Músicas com o visual antigo passam para o novo; cor e caixa escolhidas por você continuam.
- **Temas e molduras** (menu **Aparência**): oito temas prontos e um editor, com caixa ou faixa atrás da letra, borda, cantos redondos e transparência. Os temas do Holyrics vêm junto com as músicas, com o mesmo token.
- **Só para o operador**: o público não vê mais o título da música nem o número do slide.
- **Bíblia**: referência em destaque; versículo longo é dividido em partes, que as setas percorrem.
- **Miniaturas** na lista de mídias, inclusive dos vídeos.
- **Passagem suave** de um slide para o outro.
- **Imagens sem faixas pretas**: o espaço que sobra mostra a própria imagem desfocada.
- O tamanho da letra agora é em % da altura do telão.

### 🇺🇸 English
- **Bigger lyrics**: they fill the screen, with outline and shadow, and shrink by themselves when the text does not fit. Songs with the old looks move to the new ones; colors and boxes you chose are kept.
- **Themes and frames** (**Aparência** menu): eight ready themes and an editor, with a box or band behind the lyrics, border, round corners and transparency. The themes of Holyrics come with the songs, with the same token.
- **For the operator only**: the audience no longer sees the song title or slide number.
- **Bible**: highlighted reference; a long verse is split into parts, which the arrows go through.
- **Thumbnails** in the media list, videos included.
- **Smooth change** from one slide to the next.
- **Pictures without black bars**: the space left shows the picture itself, blurred.
- The size of the lyrics is now a % of the height of the output.

---

## [1.3.0] — 2026-12-29 — Músicas do Holyrics / Songs from Holyrics

### 🇧🇷 PT-BR
- **Letras → Importar do Holyrics**: traz as músicas pela API do próprio Holyrics, com um token criado por você. Não altera as já cadastradas nem o Holyrics.

### 🇺🇸 English
- **Letras → Importar do Holyrics**: brings the songs through the API of Holyrics itself, with a token you create. Neither the registered songs nor Holyrics are changed.

---

## [1.2.1] — 2026-12-28 — Vídeo atrás da letra / Video behind the lyrics

### 🇧🇷 PT-BR
- **Vídeo de fundo**: com letra ou versículo sobre um vídeo, o público via só preto atrás do texto; agora o vídeo aparece na prévia e no telão, e continua sem reiniciar ao trocar de slide.

### 🇺🇸 English
- **Background video**: with lyrics or a verse over a video, the audience only saw black behind the text; the video now shows in the preview and output, and goes on without restarting when the slide changes.

---

## [1.2.0] — 2026-12-28 — Camadas com letras e Bíblia / Layers with lyrics and Bible

### 🇧🇷 PT-BR
- **Camadas**: dois vídeos ao mesmo tempo em cada parte, com ordem, opacidade e texto por cima (botão **🗐 Camadas**). Prévia e telão mostram a mesma imagem, composta uma só vez, a até 30 quadros por segundo.
- **Letras e Bíblia sobre os vídeos**: em uma parte com camadas, slides e versículos entram por cima dos vídeos e mudam com as setas, sem reiniciar os vídeos. O público só vê o que foi enviado.
- **Vídeo com defeito nas camadas**: o outro vídeo e o texto continuam.
- **Aparência com as setas**: cor, tamanho e maiúsculas mudados durante a projeção valem também para os próximos versículos e slides.
- **Fechar o programa**: não termina mais com erro do Windows, o que às vezes acontecia com o telão usado.
- **Biblioteca**: mídia ou música removida continua fora da lista ao reabrir o programa. O arquivo nunca é apagado, e adicionar de novo o traz de volta sem criar outra cópia. Música renomeada não volta mais com o título antigo.
- **Bíblias**: a TB saiu do repositório, porque a licença da edição não está clara. Use só traduções que você possa usar.
- Ainda não há: som nas camadas, imagem ou logotipo como camada, outros modos de mistura.

### 🇺🇸 English
- **Layers**: two videos at the same time in each part, with order, opacity and text over them (**🗐 Camadas** button). Preview and output show the same picture, composed only once, at up to 30 frames per second.
- **Lyrics and Bible over the videos**: in a part with layers, slides and verses go over the videos and change with the arrow keys, without restarting the videos. The audience only sees what was sent.
- **Broken video in the layers**: the other video and the text go on.
- **Looks with the arrow keys**: color, size and upper case changed during the projection also apply to the next verses and slides.
- **Closing the program**: it no longer ends with a Windows error, which sometimes happened after using the output.
- **Library**: a removed media or song stays out of the list after reopening the program. The file is never deleted, and adding it again brings it back without another copy. A renamed song no longer comes back with the old title.
- **Bibles**: the TB left the repository, because the license of that edition is not clear. Use only translations you are allowed to use.
- Not yet: sound in layers, picture or logo as a layer, other blend modes.

---

## [1.1.1] — 2026-12-28 — Primeira versão pública / First public release

### 🇧🇷 PT-BR
- **Licença**: o programa distribuído é GPLv3 e o código próprio continua MIT; os textos vão na pasta `licenses` e no instalador.
- **Instalador menor**: só os módulos do Qt que o programa usa; saíram as cópias antigas do OpenSSL 1.x.
- **Versão única**: executável, instalador e **Ajuda → Sobre** leem o arquivo `VERSION`.
- **Perfil separado**: com `SCREENCHURCH_DATA_DIR`, as configurações e o `crash.log` ficam na mesma pasta dos dados.
- **Biblioteca**: teste garante que remover um item nunca apaga o arquivo do disco.

### 🇺🇸 English
- **License**: the distributed program is GPLv3 and the own code stays MIT; the texts are in the `licenses` folder and in the installer.
- **Smaller installer**: only the Qt modules the program uses; the old OpenSSL 1.x copies are gone.
- **Single version**: executable, installer and **Ajuda → Sobre** (about) read the `VERSION` file.
- **Separate profile**: with `SCREENCHURCH_DATA_DIR`, settings and `crash.log` stay in the data folder.
- **Library**: a test ensures that removing an item never deletes the file from the disk.

---

## [1.1.0] — 2026-12-24 — Uso interno / Internal — Telão, prévia e facilidade de uso / Output, preview and usability

### 🇧🇷 PT-BR
- **Telão**: cobre sempre o monitor inteiro e as partes se ajustam à resolução (antes abria com 640×1080 e recusava layouts em projetor menor). Botões **Detectar** e **Testar**. Projetor ligado, desligado ou com outra resolução é reconhecido com o programa aberto. Tamanhos em porcentagem, ou fixos em pixels.
- **Prévia separada do telão**: o público só vê o que foi enviado (**⬆ Enviar ao telão**, Ctrl+Enter). Parte vazia não mostra mais "Sem conteúdo" no telão.
- **Som**: cada vídeo liga e desliga a própria trilha; preparar um vídeo não corta nem mistura o som do telão.
- **Letra na prévia** em escala, igual ao telão (antes o corpo ficava cortado).
- **Botões com nome**, blackout e limpeza do telão no painel "Ao vivo", atalhos anunciados corrigidos.
- **Bíblia**: reimportar a mesma versão substitui o arquivo, sem duplicar.
- **Busca online**: cancelar responde na hora; só http/https, até 10 MB.
- **Instalador**: não cria mais uma pasta de dados vazia no OneDrive; o script acha o Inno Setup no local padrão.

### 🇺🇸 English
- **Output**: always covers the whole monitor and the parts fit its resolution (it used to open at 640×1080 and to refuse layouts on a smaller projector). **Detectar** (detect) and **Testar** (test) buttons. A projector plugged in, unplugged or set to another resolution is followed while the program runs. Sizes in percent, or fixed in pixels.
- **Preview kept apart from the output**: the audience only sees what was sent (**⬆ Enviar ao telão**, Ctrl+Enter). An empty part no longer shows "Sem conteúdo" on the output.
- **Sound**: each video switches its own track on and off; preparing a video neither cuts nor mixes with the output sound.
- **Preview text** is scaled like the output (the body used to be cut off).
- **Named buttons**, output blackout and clear in the live panel, announced shortcuts fixed.
- **Bible**: importing the same version again replaces the file instead of duplicating it.
- **Online search**: cancelling answers at once; http/https only, up to 10 MB.
- **Installer**: no longer creates an empty data folder in OneDrive; the script finds Inno Setup in its default location.

---

## [Não lançado / Unreleased] — Correções da auditoria de 12/2026 / December 2026 audit fixes

### 🇧🇷 PT-BR
- **Músicas**: importar/exportar `.txt` e importar `.json` voltaram a funcionar; título repetido pergunta antes de substituir; fundo por slide é gravado; um arquivo ruim em `songs/` não impede a abertura.
- **Projeção**: blackout por parte não é mais desfeito por troca de conteúdo; só a parte alterada é recarregada; seta não recarrega o mesmo texto várias vezes.
- **Vídeo**: repetição no fim (vídeo e fundo de texto) reinicia o VLC com `stop()` + `play()`; pausar duas vezes não volta a tocar.
- **Cópia e backup**: cancelar não trava nem derruba o programa; arquivo incompleto não fica na biblioteca; backup não inclui os backups anteriores.
- **Bíblia**: abreviação `Jo` é João; intervalos de versículos podem ser selecionados e projetados.
- **Layout, culto e biblioteca**: layout mantido com o projetor desligado; "Novo culto" confirma; arquivos JSON gravados de forma atômica; itens temporariamente indisponíveis não são apagados do banco.
- **Dependência**: `PyQt5 5.15.12` excluído (fecha ao criar `QApplication` no Windows).
- **Testes**: `python -m pytest tests` (não usa dados do usuário, Registro nem VLC).

### 🇺🇸 English
- **Songs**: `.txt` import/export and `.json` import work again; a repeated title asks before replacing; per-slide backgrounds are saved; one bad file in `songs/` no longer prevents startup.
- **Projection**: per-part blackout is no longer undone by content changes; only the changed part is reloaded; an arrow key no longer reloads the same text several times.
- **Video**: looping (video and text background) restarts VLC with `stop()` + `play()`; pausing twice no longer resumes.
- **Copy and backup**: cancelling neither freezes nor crashes the program; incomplete files do not stay in the library; a backup leaves out previous backups.
- **Bible**: the `Jo` abbreviation is John; verse ranges can be selected and projected.
- **Layout, service and library**: layout kept while the projector is unplugged; "New service" asks first; JSON files are written atomically; temporarily unavailable items are not deleted from the database.
- **Dependency**: `PyQt5 5.15.12` excluded (crashes when creating `QApplication` on Windows).
- **Tests**: `python -m pytest tests` (no user data, Registry or VLC).

---

## [v57.2] — 2026-05-17 — Finalização da auditoria / Audit follow-up

### 🇧🇷 PT-BR
- **Fonte única de versão**: novo arquivo `VERSION` na raiz é a única referência. `installer/ScreenChurch.iss` usa `#ifndef MyAppVersion` + `{#MyAppVersion}` no `OutputBaseFilename`; `build_installer_windows.ps1` lê `VERSION` e passa `/DMyAppVersion=X.Y.Z` ao ISCC.
- **Fundos de texto em vídeo**: erro do VLC em `apply_text_background` deixou de ser silencioso. Falhas vão para `crash.log` via `error_handler.log_warning`.
- **Cleanup parcial de cópia**: `_CopyWorker` agora loga via `log_warning` quando não consegue remover o arquivo parcial após cancelamento.
- **Mensagens de erro de importação**: Bíblia e música ganharam mensagens enriquecidas (nome do arquivo, linha/coluna do JSON com erro, formatos esperados). Antes: "Bíblia inválida" genérico.
- **Cap em service items persistidos**: `SERVICE_ITEMS_PERSIST_LIMIT = 500` em `main_window.service_items_for_storage` evita crescimento descontrolado do JSON em QSettings.

### 🇺🇸 English
- **Single source for the version**: new `VERSION` file at the project root is the only reference. `installer/ScreenChurch.iss` uses `#ifndef MyAppVersion` + `{#MyAppVersion}` in `OutputBaseFilename`; `build_installer_windows.ps1` reads `VERSION` and passes `/DMyAppVersion=X.Y.Z` to ISCC.
- **Text video backgrounds**: VLC errors in `apply_text_background` are no longer silent. Failures land in `crash.log` via `error_handler.log_warning`.
- **Partial copy cleanup**: `_CopyWorker` now logs via `log_warning` when it cannot remove the partial file after cancellation.
- **Import error messages**: Bible and song imports now include the file name, the JSON line/column on parse errors, and the expected formats. Previously: generic "Bíblia inválida".
- **Cap on persisted service items**: `SERVICE_ITEMS_PERSIST_LIMIT = 500` in `main_window.service_items_for_storage` prevents the QSettings JSON from growing unbounded.

---

## [v57.1] — 2026-05-17 — Auditoria de código / Code audit

### 🇧🇷 PT-BR

#### Vazamentos de recursos VLC corrigidos
- `MediaWidget.cleanup()` libera explicitamente `vlc.Instance` + 2 `MediaPlayer` (não são gerenciados pelo GC do Python, são C nativo).
- `MainWindow.closeEvent` agora chama cleanup em todos os widgets de prévia e projeção antes de sair.
- `MainWindow.remove_last_panel` e `ProjectionWindow.set_panel_count` (ao reduzir painéis) chamam cleanup antes de `deleteLater`.

#### Throttle agressivo no `save_session`
- 29 chamadas diretas viraram `request_save_session()` com debounce de 1500 ms via `QTimer`. Cada ação UI grava um JSON enorme no Windows Registry; agora bursts são coalescidos em uma única gravação.
- `closeEvent` ainda chama `save_session()` direto para garantir gravação síncrona antes de sair.

#### Busca online de músicas e backup ZIP em thread
- `OnlineSongSearchDialog.search_online()` e `fetch_lyrics_from_url()` agora usam `background_tasks.fetch_url_in_background` (QThread + QProgressDialog cancelável). Antes, um `urllib.urlopen` de 12-15 s congelava o app.
- `backup_data_folder` usa `make_archive_in_background`. ZIP da pasta `ScreenChurchData` (potencialmente vários GB) não bloqueia mais a UI.

#### Debounce nas buscas locais
- `media_search.textChanged` e `song_search.textChanged` passam por `QTimer` de 250 ms. Com 1000+ músicas, refresh por keystroke causava lag perceptível.

#### Robustez do parser bíblico
- `bible_library.normalize_verse_list` e `normalize_bible_version` agora tratam `ValueError`/`TypeError` em `int(verse.get("number"))`. Antes, uma Bíblia JSON com `"number"` malformado fazia o import inteiro falhar com mensagem genérica; agora usa o índice posicional como fallback.

### 🇺🇸 English

#### VLC resource leaks fixed
- `MediaWidget.cleanup()` explicitly releases `vlc.Instance` + 2 `MediaPlayer` (these aren't tracked by Python's GC — native C resources).
- `MainWindow.closeEvent` now calls cleanup on every preview and projection widget before exiting.
- `MainWindow.remove_last_panel` and `ProjectionWindow.set_panel_count` (when shrinking) call cleanup before `deleteLater`.

#### Aggressive throttle on `save_session`
- 29 direct calls became `request_save_session()` with a 1500 ms `QTimer` debounce. Each UI action used to write a large JSON blob to the Windows Registry; bursts now coalesce into a single write.
- `closeEvent` still calls `save_session()` directly so the last state is written synchronously before exit.

#### Online song search and backup ZIP moved to threads
- `OnlineSongSearchDialog.search_online()` and `fetch_lyrics_from_url()` now use `background_tasks.fetch_url_in_background` (QThread + cancellable QProgressDialog). A 12-15 s `urllib.urlopen` used to freeze the app.
- `backup_data_folder` uses `make_archive_in_background`. Backing up multi-GB `ScreenChurchData` no longer blocks the UI.

#### Debounce on local search inputs
- `media_search.textChanged` and `song_search.textChanged` go through a 250 ms `QTimer`. With 1000+ songs, per-keystroke refresh caused noticeable lag.

#### Bible parser robustness
- `bible_library.normalize_verse_list` and `normalize_bible_version` now catch `ValueError`/`TypeError` around `int(verse.get("number"))`. A malformed `"number"` field used to fail the whole import with a generic message; positional index is now used as a fallback.

---

## [v57] — 2026-05-17 — Estabilidade no carregamento de vídeo / Video load stability

### 🇧🇷 PT-BR
- **Fix crítico**: vídeos grandes (>50 MB ou paths com acentos) que fechavam o programa silenciosamente agora carregam com segurança.
- Carregar um vídeo num painel **não copia mais** automaticamente o arquivo para `ScreenChurchData`. A cópia só ocorre quando o operador usa explicitamente "Adicionar mídias" no menu.
- Arquivos ≥ 50 MB são copiados em **thread separada** com diálogo de progresso cancelável, evitando que o Windows marque o app como "não respondendo".
- Backend VLC usa `media_new_path` no Windows (mais robusto com caminhos contendo Unicode/acentos).
- `winId()` agora garante que o widget esteja realizado antes de vincular a superfície VLC.
- `app.py` instala um **`sys.excepthook` global** que registra qualquer erro em `ScreenChurchData/logs/crash.log` e exibe um QMessageBox em vez de fechar silenciosamente. Essencial em builds `--windowed` do PyInstaller.
- Adicionado `.gitignore` cobrindo `__pycache__/`, `build/`, `dist/`, `installer/Output/`, `.venv/`, logs e banco SQLite local.

### 🇺🇸 English
- **Critical fix**: large videos (>50 MB or paths with accents) that silently closed the program now load safely.
- Loading a video into a panel **no longer auto-copies** the file into `ScreenChurchData`. Copies only happen when the operator explicitly uses "Adicionar mídias" in the menu.
- Files ≥ 50 MB are copied on a **separate thread** with a cancellable progress dialog so Windows does not flag the app as "not responding".
- VLC backend uses `media_new_path` on Windows (more robust with Unicode/accented paths).
- `winId()` now ensures the widget is realized before binding the VLC surface.
- `app.py` installs a **global `sys.excepthook`** that logs any error to `ScreenChurchData/logs/crash.log` and shows a QMessageBox instead of closing silently. Essential for PyInstaller `--windowed` builds.
- Added `.gitignore` covering `__pycache__/`, `build/`, `dist/`, `installer/Output/`, `.venv/`, logs and the local SQLite database.

---

## [v56] — Navegação textual ao reabrir projeção / Text navigation when reopening projection
- 🇧🇷 Setas em músicas e Bíblia agora forçam a atualização direta do painel de projeção após fechar/reabrir a saída.
- 🇺🇸 Arrow-key navigation now forces the projection panel to refresh after closing/reopening the output window.

## [v55] — Navegação ao reabrir projeção / Navigation after reopening projection
- 🇧🇷 Duplo clique em slide/versículo rearma a navegação textual e força atualização do painel projetado.
- 🇺🇸 Double-clicking a slide/verse rearms text navigation and forces the projected panel to update.

## [v54] — Navegação após Esc e botão Salvar / Navigation after Esc and Save button
- 🇧🇷 Corrigido estado de navegação ao fechar projeção com Esc. Botão **💾 Salvar** virou o primeiro da barra do editor de músicas.
- 🇺🇸 Fixed navigation state when closing projection with Esc. **💾 Save** is now the first button in the song editor toolbar.

## [v53] — Duplo clique projeta automaticamente / Double-click auto-projects
- 🇧🇷 Duplo clique em slide de música ou versículo bíblico projeta imediatamente; setas continuam navegando ao vivo.
- 🇺🇸 Double-clicking a song slide or Bible verse projects immediately; arrow keys keep navigating live content.

## [v52] — Projeção direta de slides / Direct slide projection
- 🇧🇷 Letras: duplo clique em slide projeta automaticamente e abre projeção se necessário.
- 🇺🇸 Lyrics: double-clicking a slide auto-projects and opens projection if needed.

## [v51] — Dados do desenvolvedor / Developer info in About
- 🇧🇷 **Ajuda → Sobre** mostra contato do desenvolvedor (Jânio Anselmo).
- 🇺🇸 **Help → About** shows developer contact info.

## [v50] — Áudio contínuo no Preview / Continuous Preview audio
- 🇧🇷 Player de Projeção inicia com `--no-audio`. Preview vira a única fonte de áudio.
- 🇺🇸 Projection player starts with `--no-audio`. Preview becomes the sole audio source.

## [v49] — Áudio Preview e botões claros / Preview audio and clear buttons
- 🇧🇷 Política de áudio reaplicada após projetar/sync/play/pause/stop/seek. Editor: ícones com texto curto.
- 🇺🇸 Audio policy reapplied after project/sync/play/pause/stop/seek. Editor: icons with short labels.

## [v48] — Player de projeção sincronizado / Synchronized projection player
- 🇧🇷 Projeção volta a usar player próprio, sempre mudo. Preview controla; projeção sincroniza tempo/estado.
- 🇺🇸 Projection uses its own player, always muted. Preview drives; projection mirrors time/state.

## [v47] — Padronização do editor de músicas / Song editor standardization
- 🇧🇷 Barra do editor padronizada (botões fixos, ícones alinhados, 🗑 padrão).
- 🇺🇸 Standardized song editor toolbar (fixed buttons, aligned icons, 🗑 standard).

## [v46] — Gerenciamento de layouts / Layout management
- 🇧🇷 Botão de edição permite Editar/Remover preset. Primeira ativação atrasa bind da superfície VLC.
- 🇺🇸 Edit button supports Edit/Remove preset. First activation delays the VLC surface bind.

## [v45] — Edição de layouts e ícones / Layout edit and icons
- 🇧🇷 Botão ✏️ para editar layout. Ícones de limpeza padronizados (🗑). Ativação VLC mais robusta.
- 🇺🇸 ✏️ button for layout edit. Clear/delete icons standardized (🗑). More robust VLC activation.

## [v44] — Projeção suave e barra de progresso / Smooth projection and progress bar
- 🇧🇷 Troca para o telão não reinicia o decodificador VLC. Slider respeita o arraste do mouse.
- 🇺🇸 Switching to the output no longer restarts the VLC decoder. Slider respects mouse drag.

## [v42] — Refresh da superfície VLC ao projetar / VLC surface refresh on project
- 🇧🇷 Corrige tela preta sem usar Stop/Play manual. Player único; per-part Blackout continua individual.
- 🇺🇸 Fixes black screen without manual Stop/Play. Single player; per-part Blackout remains individual.

## [v41] — Fluxo de projeção limpo / Clean projection flow
- 🇧🇷 **Projetar** espelha todas as partes. Removidos checkboxes individuais de projeção; só Blackout.
- 🇺🇸 **Project** mirrors all parts. Per-part projection checkboxes removed; only Blackout remains.

## [v40] — Player único Preview→Projeção / Single-player Preview→Projection
- 🇧🇷 Preview é o único player real. Projetar redireciona saída visual sem criar segundo player nem duplicar áudio.
- 🇺🇸 Preview is the only real player. Project redirects the visual output without a second player or duplicated audio.
