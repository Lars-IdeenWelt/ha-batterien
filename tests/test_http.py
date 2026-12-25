import pytest
from homeassistant.setup import async_setup_component
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
@pytest.fixture(autouse=True)
def _c(enable_custom_integrations): yield
async def test_http(hass, hass_client, hass_ws_client):
    o=MockConfigEntry(domain="test"); o.add_to_hass(hass); ids=[]
    for n in ("A","B"):
        dev=dr.async_get(hass).async_get_or_create(config_entry_id=o.entry_id,identifiers={("test",n)},name=n,manufacturer="F",model="M")
        ids.append(er.async_get(hass).async_get_or_create("sensor","test",n,device_id=dev.id,original_device_class="battery",config_entry=o).id)
    assert await async_setup_component(hass,"frontend",{})
    hass.http.app._router.freeze=lambda:None  # wie im echten Betrieb
    c=await hass_client()
    async def post(u,j):
        r=await c.post(u,json=j); t=await r.text(); assert r.status==200,(r.status,t); return await r.json()
    r=await post("/api/config/config_entries/flow",{"handler":"batterien"}); r=await post("/api/config/config_entries/flow/"+r["flow_id"],{})
    await hass.async_block_till_done(); eid=r["result"]["entry_id"]
    r=await post("/api/config/config_entries/options/flow",{"handler":eid}); u="/api/config/config_entries/options/flow/"+r["flow_id"]
    r=await post(u,{"next_step_id":"battery"}); r=await post(u,{"battery":ids[0]}); print("FORM",r["data_schema"])
    r=await post(u,{"type":"AAA","quantity":2,"all_same":True}); assert r["type"]=="menu"
    r=await post(u,{"next_step_id":"limits"}); print("LIM",r["data_schema"]); r=await post(u,{"empty_below":15}); r=await post(u,{"next_step_id":"finish"}); assert r["type"]=="create_entry"
    print("OPT",dict(hass.config_entries.async_get_entry(eid).options))
    ws=await hass_ws_client(hass); await ws.send_json({"id":1,"type":"batterien/select","visible":[ids[1]]}); m=await ws.receive_json(); assert m["success"],m
    o=hass.config_entries.async_get_entry(eid).options["batteries"]; assert o[ids[0]]=={"type":"AAA","quantity":2,"hidden":True} and "hidden" not in o[ids[1]]
    async def cmd(n,**k):
        await ws.send_json({"id":n,"type":"batterien/set_battery",**k}); return await ws.receive_json()
    assert (await cmd(2,key=ids[1],battery_type="CR2",quantity=1))["success"]
    o=hass.config_entries.async_get_entry(eid).options["batteries"]; assert o[ids[1]]=={"type":"CR2","quantity":1} and o[ids[0]]["type"]=="AAA"
    assert (await cmd(3,key=ids[1],battery_type=None,quantity=1,all_same=True))["success"]
    assert hass.config_entries.async_get_entry(eid).options["batteries"]=={ids[0]:{"hidden":True}}
    assert not (await cmd(4,key="weg",battery_type="AA",quantity=1))["success"]
    assert not (await cmd(5,key=ids[0],battery_type="AA",quantity=0))["success"]
