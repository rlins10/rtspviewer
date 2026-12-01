# rtspviewer

Visualizador/monitor de câmeras **RTSP** da rede local, feito em Python com **PySide6**.
Não grava nada: só exibe os vídeos ao vivo.

- Layouts de **1, 2, 4, 8, 9, 10 e 12** câmeras
- **Clique** em uma câmera para ampliá-la na janela inteira; clique de novo (ou `Esc`) para voltar à grade
- **Editor de configuração dentro do programa**
- Reconexão automática quando a câmera cai
- Roda inteiramente no espaço do usuário: **não precisa de root nem de administrador**

## Requisitos

- Python 3.10 ou mais novo
- Linux, Windows ou macOS
- Câmeras acessíveis por RTSP na rede local

A única dependência Python é o `PySide6` (6.6 ou mais novo), que já traz o Qt Multimedia com o backend FFmpeg. Não é preciso instalar OpenCV, ffmpeg ou VLC.

## Instalação (sem root / sem administrador)

Troque `USUARIO` pelo seu usuário do GitHub.

### Opção 1: pipx (recomendada)

O `pipx` instala o programa em um ambiente isolado dentro da sua pasta de usuário.

```bash
python3 -m pip install --user pipx
python3 -m pipx ensurepath
pipx install git+https://github.com/rlins10/rtspviewer.git
rtspviewer
```

### Opção 2: ambiente virtual

Linux/macOS:

```bash
git clone https://github.com/rlins10/rtspviewer.git
cd rtspviewer
python3 -m venv .venv
source .venv/bin/activate
pip install .
rtspviewer
```

Windows (PowerShell):

```powershell
git clone https://github.com/rlins10/rtspviewer.git
cd rtspviewer
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
rtspviewer
```

Para desenvolvimento, use `pip install -e .`. Também funciona sem instalar o comando: `python -m rtspviewer`.

### Linux: biblioteca do sistema

O Qt 6.5 ou mais novo precisa da biblioteca `libxcb-cursor0` no sistema. Se o programa abrir com um erro sobre o plugin `xcb`, peça para o administrador instalá-la uma vez (`sudo apt install libxcb-cursor0` no Debian/Ubuntu). Depois disso, o programa em si continua rodando sem privilégios.

## Primeiro uso

Na primeira execução, o editor de configuração abre sozinho. Depois, use **Arquivo → Configurar câmeras…** (`Ctrl+,`).

1. Clique em **Adicionar** e preencha o nome e a URL RTSP.
2. Use **Subir/Descer** para definir a ordem na grade.
3. Escolha o **layout** e salve.

As câmeras ativas ocupam os espaços da grade na ordem da lista. Se houver mais câmeras do que espaços, só as primeiras são exibidas. Se houver menos, os espaços sobrando ficam vazios.

### Exemplos de URL RTSP

O caminho muda de fabricante para fabricante; consulte o manual da câmera.

```text
rtsp://usuario:senha@192.168.1.10:554/stream1

# Hikvision (substream)
rtsp://usuario:senha@192.168.1.10:554/Streaming/Channels/102

# Dahua / Intelbras (substream)
rtsp://usuario:senha@192.168.1.10:554/cam/realmonitor?channel=1&subtype=1
```

Se a senha tiver caracteres especiais (`@`, `:`, `/`, `#`), codifique-os em formato URL (por exemplo, `@` vira `%40`).

> **Dica de desempenho:** com muitas câmeras na tela, use o *substream* (resolução menor) de cada uma. Reserve o stream principal para quando ampliar uma câmera, trocando a URL no editor se quiser.

## Uso

| Ação                          | Como                                  |
| ----------------------------- | ------------------------------------- |
| Ampliar uma câmera            | Clique nela                           |
| Voltar para a grade           | Clique de novo, `Esc` ou Exibir → Voltar |
| Trocar o layout               | Exibir → Layout                       |
| Configurar câmeras            | Arquivo → Configurar câmeras… (`Ctrl+,`) |
| Tela cheia                    | `F11`                                 |

Com uma câmera ampliada, as outras são pausadas para economizar rede e CPU. Elas reconectam ao voltar para a grade.

## Onde fica a configuração

O arquivo `config.json` é salvo na pasta de configuração do usuário:

| Sistema | Caminho                                              |
| ------- | ---------------------------------------------------- |
| Linux   | `~/.config/rtspviewer/config.json` (ou `$XDG_CONFIG_HOME/rtspviewer`) |
| Windows | `%APPDATA%\rtspviewer\config.json`                   |
| macOS   | `~/Library/Application Support/rtspviewer/config.json` |

Exemplo:

```json
{
  "version": 1,
  "layout": 4,
  "reconnect_seconds": 5,
  "cameras": [
    { "name": "Garagem", "url": "rtsp://usuario:senha@192.168.1.10:554/stream1", "enabled": true },
    { "name": "Quintal", "url": "rtsp://usuario:senha@192.168.1.11:554/stream1", "enabled": true }
  ]
}
```

**Segurança:** as senhas das câmeras ficam em texto puro nesse arquivo. No Linux e no macOS ele é gravado com permissão `0600` (só o seu usuário lê). Nunca publique esse arquivo no GitHub; ele já está no `.gitignore`.

## Solução de problemas

- **"Sem sinal" / "Falha na conexão":** teste a URL em outro player (`ffplay URL` ou VLC), confirme usuário/senha e se o RTSP está habilitado na câmera.
- **Vídeo travando com muitas câmeras:** use o substream, reduza a resolução ou o bitrate na câmera, ou escolha um layout com menos câmeras.
- **Erro `Could not load the Qt platform plugin "xcb"` no Linux:** veja a seção "Linux: biblioteca do sistema".
- **Configuração corrompida:** o programa renomeia o arquivo para `config.json.bak` e começa com uma configuração vazia.

## Desenvolvimento

```bash
pip install -e .
PYTHONPATH=src python -m unittest discover -s tests -v
```

Estrutura:

```text
src/rtspviewer/
  app.py          ponto de entrada
  main_window.py  janela, grade e modo ampliado
  camera_tile.py  widget de uma câmera (QtMultimedia)
  editor.py       editor de configuração
  config.py       leitura/gravação do config.json (sem Qt)
  layouts.py      grades de 1, 2, 4, 8, 9, 10 e 12
tests/            testes da configuração e dos layouts
```
