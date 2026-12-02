# Escopo e decisões do rtspviewer

Este arquivo registra **por que** o projeto é como é, para que mudanças futuras
não o afastem do objetivo.

## Objetivo

Uma alternativa **simples e local** para ver câmeras RTSP quando o aplicativo
do fabricante ou um serviço de terceiros limita ou cobra pela visualização.
Existem projetos bem mais completos (Frigate, ZoneMinder, go2rtc, VLC, NVRs);
este existe para ser **pequeno, fácil de instalar e fácil de entender**.

## Princípio central: KISS

Antes de acrescentar algo, pergunte: isso é necessário para *ver* as câmeras?
Se não for, provavelmente não entra.

## O que o projeto faz

- Exibe câmeras RTSP da **rede local**, ao vivo.
- Layouts de 1, 2, 4, 8, 9, 10 e 12 câmeras.
- Clique para ampliar uma câmera; clique de novo ou `Esc` para voltar.
- Grupos de câmeras, cada um com seu layout, com rotação automática opcional.
- Modo tela cheia (`--fullscreen`) para TV de parede em mini PC.
- Editor de configuração dentro do próprio programa.
- Reconexão automática.

## O que o projeto NÃO faz (de propósito)

- **Não grava** vídeo.
- **Não toca áudio.**
- **Não acessa câmeras fora da rede local** (sem nuvem, sem VPN embutida).
- **Não detecta movimento, não envia alertas, não tem login de usuários.**
- **Não descobre câmeras sozinho:** as URLs são cadastradas à mão.
- Não depende de root nem de administrador: tudo roda e grava na pasta do usuário.

## Decisões de projeto

| Decisão | Motivo |
| ------- | ------ |
| Só `PySide6` como dependência | O QtMultimedia já inclui o backend FFmpeg; nada de OpenCV, VLC ou ffmpeg à parte. |
| Grupos, não paginação | Grupos têm nome ("Entrada", "Estoque") e layout próprio; páginas só dividem pela ordem da lista. |
| Só o grupo visível fica conectado | Poupa rede e CPU do mini PC, mesmo com muitas câmeras no total. |
| Rotação automática (padrão: desligada) | TV de parede costuma não ter ninguém operando; pausa quando uma câmera está ampliada. |
| Configuração em `~/.config/rtspviewer/config.json` | Segue a convenção de cada sistema, sem privilégios. |
| Arquivo gravado com permissão `0600` | As URLs RTSP podem conter usuário e senha. |
| `config.json` no `.gitignore` | Nunca publicar senhas de câmeras. |
| Configuração migra sozinha entre versões | Quem atualiza não perde o que já cadastrou. |

## Cuidados de segurança (resumo)

- RTSP não é criptografado: use só em rede confiável e **nunca encaminhe a porta 554** no roteador.
- Senhas ficam em texto puro no `config.json`.
- Habilitar RTSP muda a câmera: faça com autorização de quem responde por ela.
- Muitas câmeras limitam o número de espectadores simultâneos (em geral 4 a 6).
- Câmeras no Wi-Fi sofrem mais; o computador de visualização deve estar no cabo.

## Como o projeto deve crescer

1. Piloto pequeno: uma unidade, um mini PC, câmeras já existentes.
2. Ao lado do sistema atual, sem substituí-lo.
3. Quem se interessar pergunta; não há imposição.

## Ideias aceitáveis no futuro (só se houver necessidade real)

- `LICENSE` (por exemplo, MIT), se outras pessoas forem usar ou copiar.
- Opção para escolher o transporte RTSP (TCP/UDP), se o Qt passar a permitir.
- Ocultar o cursor do mouse no modo `--fullscreen`.

## Fora do escopo (dizer não)

Gravação, áudio, acesso remoto, alertas, detecção de movimento, contas de
usuário, interface web.
