param([Parameter(Mandatory=$true)][string]$Directory)
$ErrorActionPreference = 'Stop'
$absolute = [IO.Path]::GetFullPath($Directory)
$examiner = [Security.Principal.WindowsIdentity]::GetCurrent().User
$trusted = @($examiner.Value, 'S-1-5-18', 'S-1-5-32-544')
if (-not [IO.Directory]::Exists($absolute)) {
    $acl = New-Object Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($sid in $trusted) {
        $identity = New-Object Security.Principal.SecurityIdentifier($sid)
        $rule = New-Object Security.AccessControl.FileSystemAccessRule($identity,'FullControl','ContainerInherit,ObjectInherit','None','Allow')
        $acl.AddAccessRule($rule)
    }
    [IO.Directory]::CreateDirectory($absolute,$acl) | Out-Null
}
# Inspect existing permissions without rewriting an examiner's directory or backups.
foreach ($item in @((Get-Item -LiteralPath $absolute)) + @(Get-ChildItem -LiteralPath $absolute -File -Force)) {
    $security = Get-Acl -LiteralPath $item.FullName
    $rules = $security.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])
    foreach ($rule in $rules) {
        if ($rule.AccessControlType -eq 'Allow' -and $trusted -notcontains $rule.IdentityReference.Value -and $rule.IdentityReference.Value -ne 'S-1-3-0') {
            throw 'Runtime grants another principal access. Select a private examiner directory or review its ACL before launch.'
        }
    }
}
