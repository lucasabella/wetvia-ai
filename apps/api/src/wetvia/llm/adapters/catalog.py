"""On-demand model discovery on the same trusted endpoint as the chat adapter."""

from dataclasses import dataclass, field

import httpx


@dataclass(frozen=True)
class ModelCatalog:
    base_url: str
    model: str
    key: str | None = field(default=None, repr=False)

    async def available(self) -> list[str]:
        cloud = self.key is not None
        path, root, name = ("models", "data", "id") if cloud else ("api/tags", "models", "name")
        headers = {"Authorization": f"Bearer {self.key}"} if cloud else {}
        async with httpx.AsyncClient(timeout=5, follow_redirects=False, trust_env=False) as client:
            response = await client.get(f"{self.base_url.rstrip('/')}/{path}", headers=headers)
            response.raise_for_status()
            body = response.json()
        if not isinstance(body, dict) or not isinstance(body.get(root), list):
            raise ValueError("Invalid catalog")
        return sorted(
            {
                item[name].strip()
                for item in body[root]
                if isinstance(item, dict) and isinstance(item.get(name), str) and item[name].strip()
            }
        )
