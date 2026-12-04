#!/usr/bin/env python3
"""Patch a checked-out rclone release to support --auth-port.

Intentionally fail on upstream layout changes. Verified source layouts: rclone
v1.69.1 through v1.76.0.
This patch does not make upstream OAuth client registrations accept new ports.
"""
from pathlib import Path
import re
import sys


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one occurrence, found {count}; review upstream changes")
    return source.replace(old, new, 1)


def config_setup_error_return(source: str, anchor: str, error: str) -> str:
    """Return values for an early error return that match configSetup's results.

    rclone v1.76.0 returns (code string, pkceVerifier string, err error), while
    v1.69.1 through v1.75.x return (string, error).
    """
    label = "OAuth listener port validation"
    count = source.count(anchor)
    if count != 1:
        raise RuntimeError(f"{label}: expected one occurrence, found {count}; review upstream changes")
    start = source.rfind("\nfunc ", 0, source.index(anchor))
    match = re.match(r"\nfunc configSetup\([^\n]*\) \(([^()\n]*)\) \{\n", source[start:])
    if start < 0 or match is None:
        raise RuntimeError(f"{label}: configSetup result list not found; review upstream changes")
    zero_values = {"string": '""', "error": error}
    values = []
    for result in match.group(1).split(","):
        result_type = result.split()[-1]
        if result_type not in zero_values:
            raise RuntimeError(f"{label}: unsupported configSetup result {result.strip()!r}; review upstream changes")
        values.append(zero_values[result_type])
    if values.count(error) != 1 or values[-1] != error:
        raise RuntimeError(f"{label}: configSetup must end with one error result; review upstream changes")
    return ", ".join(values)


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: patch_auth_port.py PATH/TO/lib/oauthutil/oauthutil.go")
    file = Path(sys.argv[1])
    content = file.read_text(encoding="utf-8")
    if 'flags.IntP("auth-port"' in content:
        raise RuntimeError("--auth-port already present; investigate upstream support")

    content = replace_once(
        content,
        '"github.com/rclone/rclone/fs/config/configmap"',
        '"github.com/rclone/rclone/fs/config/configmap"\n\t"github.com/rclone/rclone/fs/config/flags"',
        "flags import",
    )
    content = replace_once(
        content,
        'var (\n\t// templateString is the template used in the authorization webserver',
        'var (\n'
        '\t// authPort is a global rclone CLI flag and also accepts RCLONE_AUTH_PORT.\n'
        '\tauthPort = flags.IntP("auth-port", "", 53682, "Local OAuth callback port; non-default values require a compatible provider redirect URI", "Config")\n'
        '\t// templateString is the template used in the authorization webserver',
        "global flag registration",
    )
    # Preserve rclone's exported redirect constants, because many backends
    # initialize OAuth configurations before command-line flags are parsed.
    helper = '''// portkeyRedirectURL updates rclone's known loopback callback URLs at
// runtime. Other redirects (including https://oauth.rclone.org/) remain intact.
func portkeyRedirectURL(original string) string {
    if *authPort == 53682 {
        return original
    }
    switch original {
    case RedirectURL, RedirectLocalhostURL, RedirectPublicURL:
        parsed, _ := url.Parse(original) // all cases above are fixed, valid URLs
        parsed.Host = net.JoinHostPort(parsed.Hostname(), strconv.Itoa(*authPort))
        return parsed.String()
    default:
        return original
    }
}

'''
    content = replace_once(
        content,
        'var OpenURL = open.Start\n',
        'var OpenURL = open.Start\n' + helper,
        "redirect rewrite helper",
    )
    content = replace_once(
        content,
        'RedirectURL:  conf.RedirectURL,',
        'RedirectURL:  portkeyRedirectURL(conf.RedirectURL),',
        "OAuth authorization and token exchange redirect",
    )
    content = replace_once(
        content,
        'fs.Logf(nil, "Make sure your Redirect URL is set to %q in your custom config.\\n", oauthConfig.RedirectURL)',
        'fs.Logf(nil, "Make sure your Redirect URL is set to %q in your custom config.\\n", portkeyRedirectURL(oauthConfig.RedirectURL))',
        "custom OAuth redirect hint",
    )
    listener_anchor = '\tauthorizeNoAutoBrowserValue, ok := m.Get(config.ConfigAuthNoBrowser)'
    port_error = 'fmt.Errorf("invalid --auth-port %d: expected 1..65535", *authPort)'
    # The configSetup result list differs between upstream releases.
    port_error_return = config_setup_error_return(content, listener_anchor, port_error)
    content = replace_once(
        content,
        listener_anchor,
        '\tif *authPort < 1 || *authPort > 65535 {\n'
        f'\t\treturn {port_error_return}\n'
        '\t}\n'
        '\tauthBindAddress := net.JoinHostPort("127.0.0.1", strconv.Itoa(*authPort))\n'
        + listener_anchor,
        "OAuth listener address and port validation",
    )
    content = replace_once(
        content,
        'server := newAuthServer(opt, bindAddress, state, authURL)',
        'server := newAuthServer(opt, authBindAddress, state, authURL)',
        "local OAuth listener",
    )
    content = replace_once(
        content,
        'authURL = "http://" + bindAddress + "/auth?state=" + state',
        'authURL = "http://" + authBindAddress + "/auth?state=" + state',
        "browser authorization URL",
    )
    file.write_text(content, encoding="utf-8")
    print(f"Applied PortKey auth-port patch to {file}")


if __name__ == "__main__":
    main()
