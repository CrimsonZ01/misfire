"""A larger made-up notebook, only for the pictures of the documentation.

Ordinary commands of public tools, as they are found in many cheatsheets. Four modules have
options from old versions or a mistake on purpose, so that there is something to see. The other
four go through the same steps as anybody's notes until the program agrees to close them.
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "plugin" / "scripts"))

from misfirelib.setup import legend  # noqa: E402

COURSE = ("Field notes: a made-up notebook", "Notas de campo: un cuaderno inventado")
CLEAN = (1, 3, 4, 7)                                        # the ones without mistakes
MODULES = [
 (("Finding what is there", "Qué hay en la red"), "nmap, masscan, fping, dig", [
  (("Hosts that answer", "Equipos que responden"), "bash", """fping -asgq <SUBNET>
nmap -sn <SUBNET> -oA hosts
nmap -sn -PE -PP <SUBNET>
sudo masscan <SUBNET> -p80,443,445 --rate 1000
nbtscan -r <SUBNET>"""),
  (("Ports and services", "Puertos y servicios"), "bash", """sudo nmap -sS -p- --min-rate 5000 -Pn -n <RHOST> -oG ports.txt
nmap -sCV -p <LPORT> <RHOST> -oN services.txt
sudo nmap -sU --top-ports 100 <RHOST>
nmap --script vuln -p445 <RHOST>
nmap --script=smb-os-discovery,smb2-time -p445 <RHOST>
sudo nmap -O --osscan-guess <RHOST>
nmap -sV --version-intensity 9 -p <LPORT> <RHOST>
nmap -T4 --max-retries 1 --open <SUBNET>"""),
  (("Names", "Nombres"), "bash", """dig axfr <DOMAIN> @<DC_IP>
dig any <DOMAIN> @<DC_IP> +noall +answer
dig +short srv _ldap._tcp.dc._msdcs.<DOMAIN> @<DC_IP>
snmpwalk -v2c -c public <RHOST>
onesixtyone -c community.txt <RHOST>
snmpwalk -v 3 -l authPriv -u <USER> -a SHA -A '<PASS>' -x AES -X '<PASS>' <RHOST>"""),
 ]),
 (("Shares and files", "Carpetas compartidas"), "nxc, smbclient, smbmap", [
  (("Listing", "Listar"), "bash", """nxc smb <SUBNET> --gen-relay-list targets.txt
nxc smb <RHOST> -u '' -p '' --shares
nxc smb <RHOST> -u guest -p '' --shares
nxc smb <RHOST> -u <USER> -p '<PASS>' --shares --filter-shares READ WRITE
nxc smb <RHOST> -u <USER> -p '<PASS>' --users
nxc smb <RHOST> -u <USER> -p '<PASS>' --rid-brute 10000
nxc smb <RHOST> -u <USER> -p '<PASS>' --sessions
nxc smb <RHOST> -u <USER> -p '<PASS>' --pass-pol
smbmap -H <RHOST> -u <USER> -p '<PASS>' -R
smbmap -H <RHOST> -u <USER> -p '<PASS>' -r <SHARE> --depth 3
smbclient -N -L //<RHOST>
enum4linux -a <RHOST>"""),
  (("Reading", "Leer"), "bash", """smbclient //<RHOST>/<SHARE> -U '<DOMAIN>\\<USER>%<PASS>' -c 'recurse ON; ls'
smbclient //<RHOST>/<SHARE> -U '<USER>%<PASS>' -c 'get <FILE>'
nxc smb <RHOST> -u <USER> -p '<PASS>' -M spider_plus
nxc smb <RHOST> -u <USER> -p '<PASS>' -M spider_plus -o DOWNLOAD_FLAG=True MAX_FILE_SIZE=100000
nxc smb <RHOST> -u <USER> -p '<PASS>' --spider <SHARE> --pattern pass
nxc smb <RHOST> -u <USER> -p '<PASS>' --get-file '<FILE>' <FILE> --share <SHARE>
nxc smb <RHOST> -u <USER> -p '<PASS>' -M gpp_password
nxc smb <RHOST> -u <USER> -p '<PASS>' -M webdav"""),
 ]),
 (("The directory", "El directorio"), "ldapsearch, bloodhound-python, bloodyAD, PowerView", [
  (("From Linux", "Desde Linux"), "bash", """ldapsearch -x -H ldap://<DC_IP> -s base namingcontexts
ldapsearch -x -H ldap://<DC_IP> -D '<USER>@<DOMAIN>' -w '<PASS>' -b '<DOMAIN_DN>' '(objectClass=user)' sAMAccountName
nxc ldap <DC_IP> -u <USER> -p '<PASS>' --users
nxc ldap <DC_IP> -u <USER> -p '<PASS>' --asreproast asrep.txt
nxc ldap <DC_IP> -u <USER> -p '<PASS>' --kerberoasting tickets.txt
nxc ldap <DC_IP> -u <USER> -p '<PASS>' --trusted-for-delegation
nxc ldap <DC_IP> -u <USER> -p '<PASS>' -M maq
nxc ldap <DC_IP> -u <USER> -p '<PASS>' -M get-desc-users
nxc ldap <DC_IP> -u <USER> -p '<PASS>' --gmsa
bloodhound-python -c All -u <USER> -p '<PASS>' -d <DOMAIN> -ns <DC_IP> --zip
bloodhound-python -c DCOnly -u <USER> --hashes :<HASH> -d <DOMAIN> -dc <DC_FQDN> -ns <DC_IP>
ldapdomaindump -u '<DOMAIN>\\<USER>' -p '<PASS>' <DC_IP> -o dump
bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' get writable --detail
bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' get object <TARGET_USER> --attr memberOf
bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' get children --otype computer
bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' get search --filter '(adminCount=1)' --attr sAMAccountName"""),
  (("From Windows", "Desde Windows"), "powershell", """Import-Module .\\PowerView.ps1
Get-Domain
Get-DomainController -Domain <DOMAIN>
Get-DomainUser -SPN -Properties samaccountname,serviceprincipalname
Get-DomainUser -PreauthNotRequired
Get-DomainGroupMember -Identity <GROUP> -Recurse
Get-DomainComputer -Unconstrained
Get-DomainComputer -OperatingSystem '*Server*' -Properties dnshostname
Find-DomainShare -CheckShareAccess
Find-LocalAdminAccess -Verbose
Get-DomainObjectAcl -Identity <TARGET_USER> -ResolveGUIDs
Get-DomainGPO -ComputerIdentity <HOST>
Get-DomainTrust -API
Get-NetSession -ComputerName <HOST>"""),
 ]),
 (("Tickets", "Tickets"), "Impacket, Rubeus, kerbrute", [
  (("From Linux", "Desde Linux"), "bash", """kerbrute userenum -d <DOMAIN> --dc <DC_IP> users.txt
kerbrute passwordspray -d <DOMAIN> --dc <DC_IP> users.txt '<PASS>'
impacket-GetNPUsers <DOMAIN>/ -usersfile users.txt -no-pass -dc-ip <DC_IP> -format hashcat -outputfile asrep.txt
impacket-GetUserSPNs <DOMAIN>/<USER>:'<PASS>' -dc-ip <DC_IP> -request -outputfile tickets.txt
impacket-getTGT <DOMAIN>/<USER>:'<PASS>' -dc-ip <DC_IP>
impacket-getTGT <DOMAIN>/<USER> -hashes :<HASH> -dc-ip <DC_IP>
impacket-getST -spn cifs/<HOST> -impersonate administrator <DOMAIN>/<SVC_USER>:'<PASS>' -dc-ip <DC_IP>
impacket-ticketer -nthash <HASH> -domain-sid <DOMAIN_SID> -domain <DOMAIN> administrator
impacket-findDelegation <DOMAIN>/<USER>:'<PASS>' -dc-ip <DC_IP>
impacket-lookupsid <DOMAIN>/<USER>:'<PASS>'@<DC_IP>
impacket-describeTicket <CCACHE>
impacket-psexec -k -no-pass <DC_FQDN>"""),
  (("From Windows", "Desde Windows"), "cmd", """Rubeus.exe asreproast /format:hashcat /outfile:asrep.txt
Rubeus.exe kerberoast /outfile:tickets.txt
Rubeus.exe kerberoast /user:<SVC_USER> /nowrap
Rubeus.exe asktgt /user:<USER> /rc4:<HASH> /ptt
Rubeus.exe s4u /user:<COMPUTER>$ /rc4:<HASH> /impersonateuser:administrator /msdsspn:cifs/<HOST> /ptt
Rubeus.exe monitor /interval:5 /nowrap
Rubeus.exe triage
Rubeus.exe dump /luid:0x3e7 /nowrap
Rubeus.exe purge
klist"""),
 ]),
 (("Certificates", "Certificados"), "certipy-ad", [
  (("Looking and asking", "Buscar y pedir"), "bash", """certipy-ad find -u <USER>@<DOMAIN> -p '<PASS>' -dc-ip <DC_IP> -vulnerable -stdout
certipy-ad find -u <USER>@<DOMAIN> -p '<PASS>' -dc-ip <DC_IP> -enabled -bloodhound
certipy-ad req -u <USER>@<DOMAIN> -p '<PASS>' -dc-ip <DC_IP> -target <DC_FQDN> -ca <CA_NAME> -template <TEMPLATE> -upn administrator@<DOMAIN>
certipy-ad auth -pfx administrator.pfx -dc-ip <DC_IP>
certipy-ad shadow auto -u <USER>@<DOMAIN> -p '<PASS>' -account <TARGET_USER> -dc-ip <DC_IP>
certipy-ad template -u <USER>@<DOMAIN> -p '<PASS>' -template <TEMPLATE> -save-old -dc-ip <DC_IP>
certipy-ad ca -u <USER>@<DOMAIN> -p '<PASS>' -ca <CA_NAME> -add-officer <USER> -dc-ip <DC_IP>
certipy-ad relay -target http://<CA_IP> -template DomainController
certipy-ad account update -u <USER>@<DOMAIN> -p '<PASS>' -user <TARGET_USER> -upn administrator -dc-ip <DC_IP>
nxc ldap <DC_IP> -u <USER> -p '<PASS>' -M adcs
certsync -u <USER> -p '<PASS>' -d <DOMAIN> -dc-ip <DC_IP> -ns <DC_IP>"""),
 ]),
 (("Passwords", "Contraseñas"), "hashcat, john, hydra", [
  (("Cracking", "Romper hashes"), "bash", """hashcat -m 1000 <HASH_FILE> rockyou.txt
hashcat -m 13100 <HASH_FILE> rockyou.txt -r /usr/share/hashcat/rules/best66.rule
hashcat -m 18200 <HASH_FILE> rockyou.txt --force
hashcat -m 5600 <HASH_FILE> rockyou.txt -w 3 -O
hashcat -a 3 -m 1000 <HASH_FILE> '?u?l?l?l?l?d?d'
hashcat -a 6 -m 1000 <HASH_FILE> rockyou.txt '?d?d'
hashcat --show -m 1000 <HASH_FILE>
hashcat --identify <HASH_FILE>
john --wordlist=rockyou.txt --format=NT <HASH_FILE>
john --show --format=NT <HASH_FILE>"""),
  (("Trying them", "Probarlas"), "bash", """hydra -L users.txt -P passwords.txt ssh://<RHOST> -t 4
hydra -l <USER> -P passwords.txt <RHOST> smb
nxc smb <RHOST> -u users.txt -p '<PASS>' --continue-on-success
nxc smb <RHOST> -u users.txt -p passwords.txt --no-bruteforce --continue-on-success
nxc winrm <RHOST> -u <USER> -H <HASH>
evil-winrm -i <RHOST> -u <USER> -H <HASH>
xfreerdp /v:<RHOST> /u:<USER> /pth:<HASH> /cert-ignore
xfreerdp /v:<RHOST> /u:<USER> /p:'<PASS>' /cert:ignore /dynamic-resolution +clipboard
impacket-secretsdump <DOMAIN>/<USER>:'<PASS>'@<RHOST>
impacket-secretsdump -just-dc-user <TARGET_USER> <DOMAIN>/<ADMIN>:'<PASS>'@<DC_IP>
impacket-secretsdump -sam sam.save -system system.save -security security.save LOCAL
nxc smb <RHOST> -u <USER> -p '<PASS>' --sam --lsa"""),
 ]),
 (("The web", "La web"), "ffuf, gobuster, sqlmap", [
  (("Content", "Contenido"), "bash", """ffuf -u http://<RHOST>/FUZZ -w common.txt -mc 200,301,302 -ac
ffuf -u http://<RHOST>/FUZZ -w common.txt -e .php,.txt,.bak -recursion -recursion-depth 2
ffuf -u http://<RHOST>/ -H 'Host: FUZZ.<DOMAIN>' -w names.txt -fs 4242
gobuster dir -u http://<RHOST>/ -w common.txt -x php,txt -t 50
gobuster vhost -u http://<DOMAIN>/ -w names.txt --append-domain
gobuster dns --domain <DOMAIN> -w names.txt
feroxbuster -u http://<RHOST>/ -w common.txt -x php --depth 3
whatweb -a 3 http://<RHOST>/
nikto -h http://<RHOST>/
wpscan --url http://<RHOST>/ --enumerate u,vp --plugins-detection aggressive"""),
  (("Requests", "Peticiones"), "bash", """curl -sk https://<RHOST>/ -o /dev/null -w '%{http_code}'
curl -X POST http://<RHOST>/login -d 'user=<USER>&pass=<PASS>' -c cookies.txt -L
curl --path-as-is http://<RHOST>/../../etc/hosts
sqlmap -u 'http://<RHOST>/item?id=1' --batch --dbs
sqlmap -r request.txt -p id --level 5 --risk 3 --dbms mysql
sqlmap -u 'http://<RHOST>/item?id=1' -D shop -T users --dump --threads 10
wget -r -np -nH http://<RHOST>/files/"""),
 ]),
 (("Leaving it as it was", "Dejarlo como estaba"), "bloodyAD, net, gpasswd", [
  (("Accounts and groups", "Cuentas y grupos"), "bash", """bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' remove groupMember <GROUP> <TARGET_USER>
bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' remove uac <TARGET_USER> -f DONT_REQ_PREAUTH
bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' remove object <TARGET_USER> servicePrincipalName
bloodyAD --host <DC_IP> -d <DOMAIN> -u <USER> -p '<PASS>' remove rbcd <HOST>$ <COMPUTER>$
sudo gpasswd -d <USER> <GROUP>
rm -f <CCACHE>"""),
  (("On Windows", "En Windows"), "cmd", """net localgroup Administrators <USER> /delete
schtasks /delete /tn <FILE> /f
reg delete HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run /v <FILE> /f
klist purge"""),
 ]),
]
OWN = [("CA_NAME", ("Certificate authority, by its own name", "Autoridad de certificación, por su propio nombre"), "name", "NORTH-CA"),
       ("CA_IP", ("Machine of the certificate authority", "Equipo de la autoridad de certificación"), "IP", "192.0.2.20"),
       ("TEMPLATE", ("Certificate template", "Plantilla de certificado"), "name", "ExampleTemplate")]


def notes(es):
    pick, body = (lambda pair: pair[es]), []
    for n, (title, tools, sections) in enumerate(MODULES, 1):
        rows = ["---", "", f"## {pick(title)}", "", f"> {('Module', 'Módulo')[es]} {n}/{len(MODULES) + 1} — {COURSE[es]}",
                f"> {('Main tools', 'Herramientas principales')[es]}: {tools}", ""]
        for i, (name, lang, commands) in enumerate(sections, 1):
            rows += [f"### {i}. {pick(name)}", "", f"```{lang}", commands, "```", ""]
        body.append("\n".join(rows))
    text = "\n".join(body)
    used = set(re.findall(r"<([A-Z_]+)>", text))
    table = []
    for line in legend(("en", "es")[es]).split("\n"):
        name = re.match(r"\| `<(\w+)>`", line)
        if not name or name.group(1) in used:
            table.append(line)
    own = [f"### {('Certificates', 'Certificados')[es]}", "",
           ("| Placeholder | What it is | Format | Made-up example | Do not confuse with |", "| Placeholder | Qué es | Formato | Ejemplo inventado | No confundir con |")[es],
           "|---|---|---|---|---|"] + [f"| `<{a}>` | {pick(b)} | {c} | `{d}` | — |" for a, b, c, d in OWN] + [""]
    return f"# {COURSE[es]}\n\n" + "\n".join(table + own) + "\n" + text.rstrip() + "\n"


def build(folder, language="en"):
    """Write the notebook in a folder and take its good modules to the end."""
    folder, es = pathlib.Path(folder), language == "es"
    (folder / "field.md").write_text(notes(es), encoding="utf-8", newline="\n")

    def misfire(*args):
        done = subprocess.run([sys.executable, str(ROOT / "plugin/scripts/misfire.py"), "--root", str(folder), *args], capture_output=True, text=True, encoding="utf-8")
        if done.returncode not in (0, 1):
            sys.exit(f"misfire {' '.join(args)}: {done.stdout}{done.stderr}")
        return done.stdout

    for n, (title, _, sections) in enumerate(MODULES, 1):
        course = folder / "material" / f"{n:02d}_{title[es]}"
        course.mkdir(parents=True)
        (course / "01_Notes.md").write_text(f"# {title[es]}\n\n" + "\n\n".join(f"## {name[es]}\n\nMade-up text." for name, _, _ in sections) + "\n", encoding="utf-8")
    misfire("init", "--document", "field.md", "--source", "material", "--modules", str(len(MODULES) + 1), "--name", "field", "--course", COURSE[es], "--language", language)
    words = json.loads(misfire("words", "--json"))
    misfire("words", "--ok", *[w["word"] for w in words])
    cover = folder / ".misfire" / "field" / "coverage"
    cover.mkdir(exist_ok=True)
    (folder / "review.json").write_text('{"mode": "full", "findings": []}', encoding="utf-8")
    for n, (title, _, sections) in enumerate(MODULES, 1):
        rows = ["file,heading,kind,target,role,status,note"] + [f"01_Notes.md,{name[es]},theory,{i}. {name[es]},main,integrated," for i, (name, _, _) in enumerate(sections, 1)]
        (cover / f"{n:02d}.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        if n not in CLEAN:
            continue
        misfire("review", str(n), "--file", str(folder / "review.json"))
        print(misfire("close", str(n)).strip().split("\n")[0])
    return folder


if __name__ == "__main__":
    build(sys.argv[1], *(sys.argv[2:3]))
