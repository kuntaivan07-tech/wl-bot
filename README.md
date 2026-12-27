# Si4enn Soft v3 — WL + Twitter

Простий десктоп-софт під **whitelist реєстрацію** і **Twitter-активності для WL**.

## Головне (меню)

### 01 Twitter · WL Activity
- Імпорт акаунтів: `username:auth_token:ct0` (+ опційно proxy)
- Mission: **Follow / Like / Comment+tags / Quote**
- Delay min–max, workers, STOP
- Результати: `twitter_mission_results.csv` + proof links

### 02 Whitelist · Register
- HTTP submit гаманців на WL endpoint сайту
- Body template: `{address}`, captcha, optional sign
- 2Captcha / CapSolver
- Proxies optional

### 03 Wallets
- Import / generate keys (автосейв `data/wallets_store.json`)
- Адреси `0x...` для WL-форм

### 04 Advanced · Mint
- Старий mint/sniper/bridge стек (якщо треба)

## Швидкий WL-флоу (як на сайтах Follow→Like→Comment)

1. **Wallets** — імпорт/генерація кошів  
2. **Twitter** — import `auth_token:ct0`, Verify  
3. Заповни mission:
   - Target @project
   - Like tweet URL (pinned)
   - Comment tweet URL + text + `@inf1 @inf2 @inf3`
   - Quote URL (якщо треба)
4. Delay `3–8` sec → **RUN WL mission**  
5. **Whitelist** — submit `0x` адрес на форму сайту (якщо є API/endpoint)

## Запуск

```bat
cd "D:\1. Soft's\robinhood-minter"
py -3 -m pip install -r requirements.txt
py -3 main.py
```

## Twitter account format

```text
username:auth_token:ct0
username:auth_token:ct0:host:port:user:pass
```

`auth_token` + `ct0` — cookies з браузерної сесії X.

## Data

- `data/twitter_accounts.json`
- `data/wallets_store.json`
- `twitter_mission_results.csv`
- `wl_results.csv`
