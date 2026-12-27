"""Create a single user-private server identity for one IP address."""

import ipaddress
import subprocess


def generate(cfg, ip):
    ip = ipaddress.IPv4Address(ip)
    cfg.mkdir(mode=0o700, parents=True, exist_ok=False)
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:P-256",
            "-nodes",
            "-days",
            "90",
            "-subj",
            "/CN=Deck",
            "-addext",
            "subjectAltName=IP:" + str(ip),
            "-addext",
            "basicConstraints=critical,CA:FALSE",
            "-addext",
            "keyUsage=critical,digitalSignature",
            "-addext",
            "extendedKeyUsage=serverAuth",
            "-keyout",
            cfg / "key.pem",
            "-out",
            cfg / "host.pem",
        ],
        check=True,
        timeout=6,
        capture_output=True,
    )
