# Copyright 2026 MSPbots.ai
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Organizations and machine groups."""

from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from ..api_client import VsaClient, VsaError
from ._common import (
    READ_ONLY,
    ClientFactory,
    ODataFilter,
    Skip,
    Top,
    fetch,
    rows_of,
    run_tool,
)

RecordId = Annotated[str, Field(pattern=r"^[1-9][0-9]{0,28}$", strict=True)]


async def _summary(client: VsaClient, path: str, kind: str, value: str) -> dict:
    key = kind + "Id"
    name = kind + "Name"
    missing = VsaError(404, "Record unavailable")
    listing = await fetch(client, path, "rows", 1, filter=f"{key} eq {value}M")
    rows = listing["rows"]
    if (
        len(rows) != 1
        or not isinstance(rows[0], dict)
        or str(rows[0].get(key)) != value
    ):
        raise missing
    details = rows_of(await client.get(f"{path}/{value}"))
    if len(details) != 1:
        raise missing
    row = details[0]
    if not isinstance(row, dict) or str(row.get(key)) != value:
        raise missing
    if not isinstance(row.get(name), str) or row[name] != rows[0].get(name):
        raise missing
    return {key: value, name: row[name]}


def register(mcp: FastMCP, client_factory: ClientFactory) -> None:
    @mcp.tool(annotations=READ_ONLY)
    async def kaseya_vsa_list_organizations(
        top: Top = 50, filter: ODataFilter = None, skip: Skip = None
    ) -> str:
        """List organizations: id, name, type, parent, contact details."""

        async def action(client: VsaClient) -> dict:
            return await fetch(
                client, "system/orgs", "organizations", top, skip, filter
            )

        return await run_tool("kaseya_vsa_list_organizations", client_factory, action)

    @mcp.tool(annotations=READ_ONLY)
    async def kaseya_vsa_list_machine_groups(
        top: Top = 50, filter: ODataFilter = None, skip: Skip = None
    ) -> str:
        """List machine groups (the organization -> group hierarchy agents belong to)."""

        async def action(client: VsaClient) -> dict:
            return await fetch(
                client, "system/machinegroups", "machine_groups", top, skip, filter
            )

        return await run_tool("kaseya_vsa_list_machine_groups", client_factory, action)

    @mcp.tool(
        annotations=READ_ONLY.model_copy(update={"destructiveHint": False}),
        meta={"category": "system", "tags": ["system", "organization"]},
    )
    async def kaseya_vsa_get_organization(orgId: RecordId) -> str:
        """Return a visible organization ID and name. Supply the exact decimal ID as text."""

        async def action(client: VsaClient) -> dict:
            return await _summary(client, "system/orgs", "Org", orgId)

        return await run_tool("kaseya_vsa_get_organization", client_factory, action)

    @mcp.tool(
        annotations=READ_ONLY.model_copy(update={"destructiveHint": False}),
        meta={"category": "system", "tags": ["system", "machine_group"]},
    )
    async def kaseya_vsa_get_machine_group(machineGroupId: RecordId) -> str:
        """Return a visible machine group ID and name. Supply the exact decimal ID as text."""

        async def action(client: VsaClient) -> dict:
            return await _summary(
                client, "system/machinegroups", "MachineGroup", machineGroupId
            )

        return await run_tool("kaseya_vsa_get_machine_group", client_factory, action)
