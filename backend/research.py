import asyncio, ipaddress, socket, re
from urllib.parse import urlsplit, urlunsplit, parse_qs, urljoin, quote
import httpx
from bs4 import BeautifulSoup

BASE = "https://lite.duckduckgo.com/lite/"


def normalize(url):
    url = urljoin(BASE, url)
    p = urlsplit(url)
    if (p.hostname or "").endswith("duckduckgo.com") and "uddg" in parse_qs(p.query):
        p = urlsplit(parse_qs(p.query)["uddg"][0])
    if (
        p.scheme not in ("http", "https")
        or not p.hostname
        or p.username is not None
        or p.port not in (None, 80, 443)
        or "\\" in p.netloc
    ):
        raise ValueError("Expected public HTTP/S URL on a standard port")
    return urlunsplit((p.scheme, p.netloc.lower(), p.path or "/", p.query, ""))


def public(ip):
    addr = ipaddress.ip_address(ip)
    # Reject translation, tunneling, multicast and special-use addresses.
    return (
        addr.is_global
        and not addr.is_multicast
        and not addr.is_reserved
        and not getattr(addr, "ipv4_mapped", None)
        and not (
            addr.version == 6
            and any(
                addr in ipaddress.ip_network(net)
                for net in ("64:ff9b::/96", "2002::/16", "2001::/32")
            )
        )
    )


async def fetch(url):
    async with httpx.AsyncClient(
        timeout=10,
        trust_env=False,
        headers={
            "User-Agent": "NexusAgent/0.1 (local research)",
            "Accept-Encoding": "identity",
        },
    ) as client:
        for _ in range(5):
            url = normalize(url)
            u = httpx.URL(url)
            host = u.raw_host.decode("ascii")
            entries = await asyncio.get_running_loop().getaddrinfo(
                host,
                u.port or (443 if u.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
            ips = [e[4][0] for e in entries]
            if not ips or any(not public(x) for x in ips):
                raise ValueError("Private or special network denied")
            ip = next((i for i in ips if ":" not in i), ips[0])
            async with client.stream(
                "GET",
                u.copy_with(host=ip),
                headers={"Host": u.netloc.decode()},
                extensions={"sni_hostname": host},
            ) as r:
                if r.is_redirect and "location" in r.headers:
                    url = urljoin(url, r.headers["location"])
                    continue
                if r.status_code in (403, 429):
                    raise ValueError(
                        "Site blocked or rate-limited the request. Try later."
                    )
                if not r.is_success:
                    raise ValueError(f"Site returned HTTP {r.status_code}")
                if (
                    not re.search(
                        r"text/(html|plain)|application/xhtml",
                        r.headers.get("content-type", ""),
                    )
                    or r.headers.get("content-encoding", "identity") != "identity"
                ):
                    raise ValueError("Unsupported page format")
                buf = bytearray()
                async for chunk in r.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf) > 2000000:
                        raise ValueError("Page exceeds 2 MB")
                return url, BeautifulSoup(bytes(buf), "html.parser")
        raise ValueError("Too many redirects")


def results(soup):
    if (
        soup.select_one("#challenge-form,.anomaly-modal")
        or "captcha" in soup.get_text().lower()[:120]
    ):
        raise ValueError("Search requires verification. Please try again later.")
    seen = set()
    out = []
    for a in soup.select("a.result-link"):
        try:
            url = normalize(a.get("href", ""))
        except ValueError:
            continue
        if url in seen:
            continue
        seen.add(url)
        snippet = a.find_next(class_="result-snippet")
        out.append(
            dict(
                title=a.get_text(" ", strip=True),
                url=url,
                snippet=snippet.get_text(" ", strip=True) if snippet else "",
            )
        )
    return out[:10]


async def research(query=None, url=None):
    source, soup = await fetch(BASE + "?q=" + quote(query, safe="") if query else url)
    if query:
        return dict(source=source, results=results(soup))
    for el in soup.select(
        "script,style,noscript,nav,footer,header,iframe,form,svg,[hidden]"
    ):
        el.decompose()
    return dict(
        url=source,
        title=soup.title.get_text(strip=True) if soup.title else source,
        content=(soup.find("article") or soup.find("main") or soup).get_text(
            " ", strip=True
        )[:18000],
    )
