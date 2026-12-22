# wg-easy v14.18.1 — справочник API + примеры на Python/Django

> Образ `weejewel/wg-easy`, ветка v14. Веб-интерфейс и API живут на порту **51821** (HTTP).
> API официально нестабильный: эндпоинты могут меняться между версиями без предупреждения.
> Для v15 (`ghcr.io/wg-easy/wg-easy`) пути другие (`/api/client` вместо `/api/wireguard/client`) — этот документ только про v14.

---

## 1. Аутентификация

В v14 используется **сессионная кука** (`connect.sid`). Логин — тем же паролем, что и в веб-морде.

| Действие | Метод | Путь |
|---|---|---|
| Логин (создать сессию) | `POST` | `/api/session` |
| Проверить сессию | `GET` | `/api/session` |
| Логаут | `DELETE` | `/api/session` |

```bash
BASE=http://127.0.0.1:51821

# логин — кука сохраняется в файл
curl -s -c cookies.txt -X POST "$BASE/api/session" \
  -H 'Content-Type: application/json' -d '{"password":"СуперПароль"}'

# проверить
curl -s -b cookies.txt "$BASE/api/session"

# логаут
curl -s -b cookies.txt -X DELETE "$BASE/api/session"
```

Ответ на `GET /api/session`:

```json
{ "authenticated": true, "remember": false }
```

Важно: сессия живёт, пока жив процесс wg-easy. После `docker restart wg-easy` кука
перестаёт работать — нужно залогиниться заново. Клиент в разделе 2 делает это автоматически.

---

## 2. Справочник эндпоинтов

### Клиенты — `/api/wireguard/client`

| Действие | Метод | Путь | Тело (JSON) |
|---|---|---|---|
| Список клиентов | `GET` | `/api/wireguard/client` | — |
| Создать клиента | `POST` | `/api/wireguard/client` | `{"name": "laptop"}` |
| Один клиент | `GET` | `/api/wireguard/client/:id` | — |
| Конфиг клиента (текст) | `GET` | `/api/wireguard/client/:id/configuration` | — |
| QR-код (SVG) | `GET` | `/api/wireguard/client/:id/qrcode.svg` | — |
| Одноразовая ссылка | `POST` | `/api/wireguard/client/:id/oneTimeLink` | — |
| Включить | `POST` | `/api/wireguard/client/:id/enable` | — |
| Отключить | `POST` | `/api/wireguard/client/:id/disable` | — |
| Удалить | `DELETE` | `/api/wireguard/client/:id` | — |
| Сменить имя | `POST` | `/api/wireguard/client/:id/updateName` | `{"name": "новое имя"}` |
| Сменить адрес | `POST` | `/api/wireguard/client/:id/updateAddress` | `{"address": "10.8.0.9"}` |

Примечания:

- `id` клиента — числовой, берётся из списка (`GET /api/wireguard/client`, поле `id`).
- Удаление в v14 — именно **`DELETE`** на сам ресурс. Если сборка отвечает 404,
  попробуйте запасной вариант `POST /api/wireguard/client/:id/delete`.
- `oneTimeLink` работает только при `WG_ENABLE_ONE_TIME_LINKS=true`; в ответе приходит
  хэш, а ссылка для клиента имеет вид `http://host:51821/?<hash>`.

### Вспомогательные (инфраструктурные) эндпоинты

| Действие | Метод | Путь | Ответ |
|---|---|---|---|
| Версия wg-easy | `GET` | `/api/release` | строка версии |
| Текущая локаль | `GET` | `/api/lang` | `"ru"` |
| Remember-me включён? | `GET` | `/api/remember-me` | `true` / `false` |

### Метрики Prometheus

```bash
curl -s http://127.0.0.1:51821/metrics/prometheus
```

Метрики: `wireguard_configured_peers`, `wireguard_enabled_peers`,
`wireguard_connected_peers`, `wireguard_sent_bytes`, `wireguard_received_bytes`,
`wireguard_latest_handshake_seconds`.

---

## 3. Формат объекта клиента (JSON)

Пример элемента из `GET /api/wireguard/client`:

```json
{
  "id": 1,
  "name": "laptop",
  "enabled": true,
  "address": "10.8.0.2",
  "privateKey": "ABCD...",
  "publicKey": "XYZ...",
  "presharedKey": null,
  "allowedIps": "0.0.0.0/0",
  "dns": "1.1.1.1",
  "persistentKeepalive": 0,
  "endpoint": "vpn.example.com:51820",
  "latestHandshakeAt": "2026-12-22T08:15:00.000Z",
  "transferRx": 104857600,
  "transferTx": 52428800,
  "trafficRx": 104857600,
  "trafficTx": 52428800,
  "createdAt": "2026-11-01T10:00:00.000Z",
  "updatedAt": "2026-12-01T12:00:00.000Z"
}
```

`transferRx/transferTx` — суммарный трафик за всё время; `trafficRx/trafficTx` —
трафик с момента последнего handshake. Размеры в байтах.

---

## 4. Python-клиент (requests)

Готовый класс: сам залогинится, сам обновит сессию после рестарта контейнера,
умеет фолбэк на удаление.

```python
# wg_easy_client.py
import requests


class WgEasyError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(f"wg-easy API [{status}]: {message}")


class WgEasyClient:
    def __init__(self, base_url, password, timeout=15):
        self.base = base_url.rstrip("/")
        self.password = password
        self.timeout = timeout
        self.session = requests.Session()

    # ---------- внутреннее ----------

    def _logged_in(self) -> bool:
        try:
            r = self.session.get(f"{self.base}/api/session", timeout=self.timeout)
            return r.status_code == 200 and r.json().get("authenticated") is True
        except Exception:
            return False

    def _ensure_auth(self):
        if not self._logged_in():
            r = self.session.post(
                f"{self.base}/api/session",
                json={"password": self.password},
                timeout=self.timeout,
            )
            if r.status_code != 200:
                raise WgEasyError(r.status_code, "Не удалось авторизоваться")

    def _request(self, method, path, **kwargs):
        self._ensure_auth()
        r = self.session.request(method, f"{self.base}{path}",
                                 timeout=self.timeout, **kwargs)
        if r.status_code >= 400:
            raise WgEasyError(r.status_code, r.text[:300])
        return r

    def _json(self, method, path, **kwargs):
        return self._request(method, path, **kwargs).json()

    # ---------- сессия ----------

    def login(self):          # принудительно перелогиниться
        self.session = requests.Session()
        self._ensure_auth()

    def logout(self):
        return self._json("DELETE", "/api/session")

    def session_status(self):
        return self._json("GET", "/api/session")

    # ---------- клиенты ----------

    def list_clients(self):
        return self._json("GET", "/api/wireguard/client")

    def create_client(self, name: str):
        return self._json("POST", "/api/wireguard/client", json={"name": name})

    def get_client(self, client_id):
        return self._json("GET", f"/api/wireguard/client/{client_id}")

    def get_config(self, client_id) -> str:          # текст .conf
        return self._request("GET", f"/api/wireguard/client/{client_id}/configuration").text

    def get_qr_svg(self, client_id) -> bytes:        # SVG-картинка
        return self._request("GET", f"/api/wireguard/client/{client_id}/qrcode.svg").content

    def one_time_link(self, client_id):
        return self._json("POST", f"/api/wireguard/client/{client_id}/oneTimeLink")

    def enable_client(self, client_id):
        return self._json("POST", f"/api/wireguard/client/{client_id}/enable")

    def disable_client(self, client_id):
        return self._json("POST", f"/api/wireguard/client/{client_id}/disable")

    def rename_client(self, client_id, name: str):
        return self._json("POST", f"/api/wireguard/client/{client_id}/updateName",
                          json={"name": name})

    def set_address(self, client_id, address: str):
        return self._json("POST", f"/api/wireguard/client/{client_id}/updateAddress",
                          json={"address": address})

    def delete_client(self, client_id):
        try:
            return self._json("DELETE", f"/api/wireguard/client/{client_id}")
        except WgEasyError as e:
            if e.status == 404:   # фолбэк для старых сборок
                return self._json("POST", f"/api/wireguard/client/{client_id}/delete")
            raise

    # ---------- удобное ----------

    def stats(self):
        """Список клиентов в человекочитаемом виде."""
        rows = []
        for c in self.list_clients():
            rows.append({
                "id": c["id"],
                "name": c["name"],
                "enabled": c["enabled"],
                "online": c.get("latestHandshakeAt") is not None,
                "rx_gb": round((c.get("trafficRx") or 0) / 1024**3, 2),
                "tx_gb": round((c.get("trafficTx") or 0) / 1024**3, 2),
            })
        return rows
```

### Примеры использования

```python
from wg_easy_client import WgEasyClient

wg = WgEasyClient("http://127.0.0.1:51821", password="СуперПароль")

# все клиенты
for s in wg.stats():
    print(s)
# {'id': 1, 'name': 'laptop', 'enabled': True, 'online': True, 'rx_gb': 0.1, 'tx_gb': 0.05}

# создать клиента и забрать конфиг
c = wg.create_client("korov")
client_id = c["id"]
print(wg.get_config(client_id))

# QR в файл для мобильного клиента игрока
with open(f"qr_{client_id}.svg", "wb") as f:
    f.write(wg.get_qr_svg(client_id))

# отключить / включить / переименовать / удалить
wg.disable_client(client_id)
wg.enable_client(client_id)
wg.rename_client(client_id, "korov-laptop")
wg.delete_client(client_id)

# одноразовая ссылка (если включено WG_ENABLE_ONE_TIME_LINKS)
print(wg.one_time_link(client_id))
```

---

## 5. Интеграция в Django

### 5.1. Сервис (app/wg/service.py)

Пароль хранится в окружении, а не в коде. Сервис создаётся лениво и переиспользуется.

```python
# app/wg/service.py
import os
from functools import lru_cache
from wg_easy_client import WgEasyClient


@lru_cache
def get_wg() -> WgEasyClient:
    return WgEasyClient(
        base_url=os.environ.get("WG_EASY_URL", "http://127.0.0.1:51821"),
        password=os.environ["WG_EASY_PASSWORD"],   # raise, если не задан
    )
```

```bash
# .env / переменные окружения
WG_EASY_URL=http://127.0.0.1:51821
WG_EASY_PASSWORD=СуперПароль
```

### 5.2. JSON API поверх wg-easy (views.py)

Обёртка для своего портала: управление клиентами VPN из интерфейса альянса.

```python
# app/wg/views.py
import json

from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .service import get_wg
from .client import WgEasyError


@require_GET
def wg_clients(request):
    return JsonResponse(get_wg().stats(), safe=False)


@require_POST
def wg_client_create(request):
    name = json.loads(request.body or "{}").get("name")
    if not name:
        return JsonResponse({"error": "name required"}, status=400)
    client = get_wg().create_client(name)
    return JsonResponse(client, status=201)


@require_POST
def wg_client_toggle(request, client_id: int):
    enable = json.loads(request.body or "{}").get("enable")
    wg = get_wg()
    try:
        result = wg.enable_client(client_id) if enable else wg.disable_client(client_id)
    except WgEasyError as e:
        return JsonResponse({"error": str(e)}, status=e.status)
    return JsonResponse({"ok": True, "result": result})


@require_GET
def wg_client_config(request, client_id: int):
    """Отдаёт .conf на скачивание."""
    conf = get_wg().get_config(client_id)
    response = HttpResponse(conf, content_type="text/plain")
    response["Content-Disposition"] = f'attachment; filename="wg_client_{client_id}.conf"'
    return response
```

```python
# urls.py
from django.urls import path
from . import views

urlpatterns = [
    path("wg/clients/", views.wg_clients),
    path("wg/clients/create/", views.wg_client_create),
    path("wg/clients/<int:client_id>/toggle/", views.wg_client_toggle),
    path("wg/clients/<int:client_id>/config/", views.wg_client_config),
]
```

> Практика: если view'ы открываются на портале только админам — оберните их
> `@login_required` (или `@user_passes_test(lambda u: u.is_staff)`), а для обычных
> пользователей отдавайте конфиг/QR только по их же клиенту.

### 5.3. Management-команда (годится и для cron)

```python
# app/wg/management/commands/wg_stats.py
import json

from django.core.management.base import BaseCommand

from app.wg.service import get_wg


class Command(BaseCommand):
    help = "Сводка по клиентам wg-easy"

    def add_arguments(self, parser):
        parser.add_argument("--json", action="store_true")

    def handle(self, *args, **options):
        stats = get_wg().stats()
        if options["json"]:
            self.stdout.write(json.dumps(stats))
            return
        for s in stats:
            state = "вкл" if s["enabled"] else "выкл"
            self.stdout.write(
                f"#{s['id']:<4} {s['name']:<20} {state:<4} "
                f"↓{s['rx_gb']} ГБ ↑{s['tx_gb']} ГБ"
            )
```

```bash
python manage.py wg_stats
python manage.py wg_stats --json   # удобно для дальнейшей обработки
```

### 5.4. DRF-вариант (если портал на Django REST Framework)

```python
# app/wg/api.py
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from .service import get_wg


@api_view(["GET"])
def clients(request):
    return Response(get_wg().stats())


@api_view(["POST"])
@permission_classes([IsAdminUser])
def create_client(request):
    name = request.data.get("name")
    if not name:
        return Response({"name": ["обязательное поле"]}, status=status.HTTP_400_BAD_REQUEST)
    return Response(get_wg().create_client(name), status=status.HTTP_201_CREATED)


@api_view(["POST", "DELETE"])
@permission_classes([IsAdminUser])
def client_detail(request, client_id: int):
    wg = get_wg()
    if request.method == "DELETE":
        wg.delete_client(client_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
    # POST /clients/<id>/ с телом {"action": "enable" | "disable"}
    action = request.data.get("action")
    if action == "enable":
        return Response(wg.enable_client(client_id))
    if action == "disable":
        return Response(wg.disable_client(client_id))
    return Response({"error": "unknown action"}, status=status.HTTP_400_BAD_REQUEST)
```

---

## 6. Ошибки и нюансы

| Ситуация | Что происходит | Что делать |
|---|---|---|
| `401/403` на любой запрос | Кука умерла (рестарт контейнера) | Клиент сам перелогинится (`_ensure_auth`) |
| `404` на `DELETE .../client/:id` | Особенность сборки | Фолбэк `POST .../client/:id/delete` (уже в клиенте) |
| `404` на `oneTimeLink` | Не включены one-time links | `WG_ENABLE_ONE_TIME_LINKS=true` в docker-compose |
| `500` при создании клиента | Нет свободных адресов в подсети | Расширить подсеть в конфиге wg-easy или задать адрес вручную через `updateAddress` |
| Порт 51821 наружу | API + веб-морда по HTTP | Прячьте за reverse proxy с HTTPS; пароль в куке передаётся открытым текстом |

Rate limiting в wg-easy нет: если дёргаете API из веб-морды портала, ограничивайте
свою сторону (кэш ответов `stats`, например, на 30–60 секунд), чтобы не долбить
панель на каждый запрос пользователя.

---

*Составлено по исходникам v14 и неофициальным обёрткам API; официального описания эндпоинтов у wg-easy нет, поведение сверяйте на своей сборке 14.18.1.*
