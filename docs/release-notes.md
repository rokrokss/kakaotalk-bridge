# Claude 연결과 재시작 후 수집 복구

claude.ai의 사용자 지정 커넥터로 Bridge를 연결할 수 있게 했고, 태블릿을 다시 켠 뒤 수집이 멈췄는데도 상태 점검은 정상으로 보이던 문제를 고쳤습니다. 0.3.1부터 0.4.0까지에서 바로 업데이트할 수 있습니다.

## 주요 변경

- **재시작 후 멈추던 수집:** Bridge를 다시 켠 뒤 Android가 수집기의 ADB 키를 거부하면 수집기가 다시 연결하지 않아 수집이 멈추고, 태블릿에 USB 디버깅 허용 창이 남았습니다. `adb-init`이 태블릿 키 폴더(`/data/misc/adb`)의 setgid를 지키지 못해, Android가 다시 쓴 키 파일을 adbd가 읽지 못한 것이 원인입니다. 이제 이 권한을 유지하며, 유지하지 못하면 Android를 시작하지 않고 알립니다. 수집기와 device-agent는 거부된 연결을 끊고 다시 연결합니다.
- **상태 점검의 태블릿 연결:** `kakaotalk-bridge doctor`가 수집기의 ADB 인증 상태를 보여 주고, 태블릿이 수집기 키를 거부하면 확인 필요로 표시합니다. Android가 시작 중이면 연결 대기로만 표시합니다.
- **Claude 사용자 지정 커넥터:** **AI 연결 → AI 연결 설정**에 **Claude**가 추가되었습니다. 기존 HTTPS 주소나 Tailscale Funnel 주소를 claude.ai에 커넥터로 추가하면 claude.ai·Claude Desktop·모바일 앱과 Claude Duet에서 쓸 수 있습니다. Claude는 Bridge가 알리는 모든 범위를 요청하므로 **메시지 전송(`kakao.send`)도 함께 허용됩니다.** 개인 OpenAI 터널과 로컬 stdio는 Claude 커넥터에 쓸 수 없습니다. [Claude 연결](https://github.com/rokrokss/kakaotalk-bridge/blob/main/docs/dot-plugin.md#claude)
- **이전 MCP 버전:** OAuth로 연결하는 클라이언트가 `initialize`로 시작하는 이전 MCP 버전(`2025-11-25`, `2025-06-18`, `2025-03-26`, `2024-11-05`)으로도 접속할 수 있습니다. 이벤트는 `2026-07-28`에서만 알립니다.

## 업데이트 방법

0.3.1부터 0.4.0까지를 쓰고 있다면 `kakaotalk-bridge upgrade`를 실행하거나 설치 명령을 다시 실행하세요. 저장된 메시지·설정·카카오톡 로그인은 그대로 유지되며, 태블릿 키 폴더의 권한은 업데이트할 때 바로잡힙니다.

```bash
curl -fsSL https://raw.githubusercontent.com/rokrokss/kakaotalk-bridge/main/install.sh | bash
```

0.3.0 이하를 쓰고 있다면 0.3.1과 마찬가지로 삭제한 뒤 새로 설치해야 합니다. [삭제 안내](https://github.com/rokrokss/kakaotalk-bridge/blob/main/docs/operations.md#uninstall)

## 확인한 범위

자동 테스트로 키 폴더의 setgid가 빠졌을 때 `adb-init`이 멈추는 동작, 거부된 ADB 연결을 끊고 다시 연결하는 동작, 상태 점검의 태블릿 연결 표시, Claude CIMD 등록과 리디렉션 제한을 확인했습니다. 함께, Apple Silicon Mac의 Lima VM에서 실제 카카오톡 계정으로 수집 중인 설치에서 다음을 확인했습니다.

- 0.4.0에서 설치 명령을 다시 실행해 이 버전의 시험판(v0.4.1-rc.1)으로 업데이트했습니다. 인증 키, 볼륨, 이미지 주소 외의 `.env`는 그대로였고, 이미지 주소는 시험판의 `release.json`과 같았습니다. 상태 점검이 모두 정상이었고 수집이 이어졌습니다.
- 업데이트로 태블릿 키 폴더의 setgid가 돌아왔습니다. VM을 끈 뒤 설치 명령으로 다시 켜도 Android가 첫 연결부터 수집기 키를 받아들였고 허용 창은 뜨지 않았습니다. 다시 실행한 설치 명령은 업데이트하지 않았습니다.
- 키 파일을 adbd가 읽지 못하게 해 같은 장애를 만들자 상태 점검이 태블릿 연결을 확인 필요로 보고했고, 키 파일을 되돌리자 수집기가 스스로 다시 연결해 30초 안에 수집을 이어 갔습니다.

Claude 커넥터는 소스로 설치한 계정 없는 테스트 VM에서 claude.ai와 Claude Duet으로 확인했으며, 이 실제 설치에는 연결하지 않았습니다. `kakaotalk-bridge upgrade` 명령으로의 업데이트, Linux 설치에서의 업데이트, 실제 Mac 잠자기와 재시동은 확인하지 않았습니다.

새로 설치하는 방법과 실행 조건은 [설치 안내](https://github.com/rokrokss/kakaotalk-bridge/blob/main/docs/quickstart.md)를 참고하세요.

`SHA256SUMS`로 수동 다운로드를 검사할 수 있으며, GitHub CLI의 `gh attestation verify <파일> --repo rokrokss/kakaotalk-bridge`로 출처 증명을 확인할 수 있습니다.
