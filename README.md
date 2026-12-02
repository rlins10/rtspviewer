# rtspviewer

Visualizador/monitor de câmeras **RTSP** da rede local, feito em Python com **PySide6**.
Só exibe o vídeo ao vivo: não grava e não toca áudio.

- Layouts de **1, 2, 4, 8, 9, 10 e 12** câmeras
- **Grupos** de câmeras (por exemplo, "Entrada", "Estoque"), cada um com seu layout, com **rotação automática** opcional
- **Clique** em uma câmera para ampliá-la na janela inteira; clique de novo (ou `Esc`) para voltar à grade
- **Editor de configuração dentro do programa**
- Modo **tela cheia** (`--fullscreen`) para TV de parede
- Reconexão automática quando a câmera cai
- Roda inteiramente no espaço do usuário: **não precisa de root nem de administrador**

## Requisitos

- Python 3.10 ou mais novo
- Linux, Windows ou macOS
- Câmeras acessíveis por RTSP **na mesma rede** do computador que roda o programa

A única dependência Python é o `PySide6` (6.6 ou mais novo), que já traz o Qt Multimedia com o backend FFmpeg. Não é preciso instalar OpenCV, ffmpeg ou VLC.

## Instalação (sem root / sem administrador)

Troque `USUARIO` pelo seu usuário do GitHub.

### Opção 1: pipx (recomendada)

O `pipx` instala o programa em um ambiente isolado dentro da sua pasta de usuário.

```bash
python3 -m pip install --user pipx
python3 -m pipx ensurepath
pipx install git+https://github.com/USUARIO/rtspviewer.git
rtspviewer
```

### Opção 2: ambiente virtual

Linux/macOS:

```bash
git clone https://github.com/USUARIO/rtspviewer.git
cd rtspviewer
python3 -m venv .venv
source .venv/bin/activate
pip install .
rtspviewer
```

Windows (PowerShell):

```powershell
git clone https://github.com/USUARIO/rtspviewer.git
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

1. Na coluna da esquerda, crie os **grupos** (`+`) e dê um nome a cada um (duplo clique). Para poucas câmeras, um grupo só basta.
2. Com um grupo selecionado, clique em **Adicionar** e preencha o nome e a URL RTSP de cada câmera. Use **Subir/Descer** para definir a ordem na grade.
3. Escolha o **layout do grupo**.
4. Se for usar em TV de parede, defina a **rotação automática** (em segundos) e salve.

As câmeras ativas ocupam os espaços da grade na ordem da lista. Se houver mais câmeras do que espaços, só as primeiras são exibidas. Se houver menos, os espaços sobrando ficam vazios.

### Exemplos de URL RTSP

O caminho muda de fabricante para fabricante; consulte o manual da câmera. Em várias câmeras Ezviz/Hikvision a conta é `admin`, mas isso varia conforme o modelo e o firmware, e nem todo modelo oferece RTSP.

```text
rtsp://usuario:senha@192.168.1.10:554/stream1

# Hikvision (substream)
rtsp://usuario:senha@192.168.1.10:554/Streaming/Channels/102

# Dahua / Intelbras (substream)
rtsp://usuario:senha@192.168.1.10:554/cam/realmonitor?channel=1&subtype=1
```

Se a senha tiver caracteres especiais (`@`, `:`, `/`, `#`), codifique-os em formato URL (por exemplo, `@` vira `%40`).

> **Dica de desempenho:** com muitas câmeras na tela, use o *substream* (resolução menor) de cada uma. Só o grupo visível fica conectado; os outros ficam parados até serem abertos.

## Uso

| Ação                          | Como                                      |
| ----------------------------- | ----------------------------------------- |
| Ampliar uma câmera            | Clique nela                               |
| Voltar para a grade           | Clique de novo, `Esc` ou Exibir → Voltar  |
| Ir direto a um grupo          | Teclas `1` a `9` ou menu Grupos           |
| Próximo / anterior grupo      | `→` / `←` (ou `PgDn` / `PgUp`)            |
| Trocar o layout do grupo      | Exibir → Layout do grupo                  |
| Configurar câmeras            | Arquivo → Configurar câmeras… (`Ctrl+,`)  |
| Tela cheia                    | `F11`                                     |

Com uma câmera ampliada, as outras são pausadas para economizar rede e CPU, e a rotação automática também pausa. Tudo reconecta ao voltar para a grade.

A rotação automática só age com dois ou mais grupos, pula grupos sem câmeras ativas e reinicia a contagem quando você troca de grupo manualmente.

## TV de parede (mini PC)

Abra direto em tela cheia:

```bash
rtspviewer --fullscreen
```

### Abrir sozinho ao ligar o computador (sem root)

**Linux** (arquivo na pasta do usuário). Descubra o caminho do comando com `which rtspviewer` (com `pipx`, costuma ser `~/.local/bin/rtspviewer`) e crie `~/.config/autostart/rtspviewer.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=rtspviewer
Exec=/home/USUARIO/.local/bin/rtspviewer --fullscreen
X-GNOME-Autostart-enabled=true
```

**Windows:** pressione `Win + R`, digite `shell:startup` e crie nessa pasta um atalho para o `rtspviewer.exe` com `--fullscreen` no final do destino. O executável fica em `.venv\Scripts\rtspviewer.exe` (ambiente virtual) ou aparece em `where rtspviewer` (pipx).

Para repetir a instalação em vários mini PCs, configure um e copie o `config.json` (veja abaixo) para os outros.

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
  "version": 2,
  "reconnect_seconds": 5,
  "rotate_seconds": 20,
  "groups": [
    {
      "name": "Entrada",
      "layout": 4,
      "cameras": [
        { "name": "Portaria", "url": "rtsp://usuario:senha@192.168.1.10:554/stream1", "enabled": true },
        { "name": "Garagem", "url": "rtsp://usuario:senha@192.168.1.11:554/stream1", "enabled": true }
      ]
    },
    {
      "name": "Estoque",
      "layout": 2,
      "cameras": [
        { "name": "Doca", "url": "rtsp://usuario:senha@192.168.1.12:554/stream1", "enabled": true }
      ]
    }
  ]
}
```

Arquivos da versão anterior (uma lista única de câmeras) são migrados automaticamente para um grupo chamado "Principal".

## Segurança

O rtspviewer só abre conexões de saída para as câmeras: não abre porta, não aceita conexões e não envia nada para a internet. Mesmo assim, vale conhecer os limites:

- **O RTSP não é criptografado.** Na rede local, quem capturar o tráfego pode ver o vídeo e as credenciais. Mantenha as câmeras em uma rede confiável (de preferência separada) e **nunca encaminhe a porta 554 no roteador**.
- **As senhas ficam em texto puro** no `config.json`. No Linux e no macOS o arquivo é gravado com permissão `0600` (só o seu usuário lê), mas isso não protege contra quem tem acesso à sua conta ou ao disco. Proteja o login do computador e **nunca publique esse arquivo** (ele já está no `.gitignore`).
- **Habilitar o RTSP muda a câmera:** ela passa a aceitar conexões locais, e a senha dela é compartilhada com o computador de visualização. Faça isso só com autorização de quem responde pelas câmeras e, quando o modelo permitir, use uma conta só de visualização.
- **Limite de conexões:** muitas câmeras aceitam poucos espectadores ao mesmo tempo (em geral de 4 a 6). Vários computadores abrindo a mesma câmera, somados ao aplicativo do fabricante, podem fazer a câmera recusar conexões.
- **Só funciona na rede local.** Para ver câmeras de outro lugar seria preciso uma VPN, que está fora do escopo deste projeto.
- É um projeto simples, sem auditoria de segurança, sem controle de usuários e sem registro de acessos.

## Solução de problemas

- **"Sem sinal" / "Falha na conexão":** teste a URL em outro player (`ffplay URL` ou VLC), confirme usuário/senha e se o RTSP está habilitado na câmera.
- **Vídeo travando com muitas câmeras:** use o substream, reduza a resolução ou o bitrate na câmera, ou escolha um layout com menos câmeras. Câmeras no Wi-Fi sofrem mais; o computador de visualização deve estar no cabo.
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
  app.py          ponto de entrada e opção --fullscreen
  main_window.py  janela, grupos, rotação, grade e modo ampliado
  camera_tile.py  widget de uma câmera (QtMultimedia)
  editor.py       editor de configuração (grupos e câmeras)
  config.py       leitura/gravação do config.json (sem Qt)
  layouts.py      grades de 1, 2, 4, 8, 9, 10 e 12
tests/            testes da configuração, da migração e dos layouts
```
