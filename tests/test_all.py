import pytest
from homeassistant.setup import async_setup_component
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from custom_components.batterien.library import BatteryLibrary

@pytest.fixture(autouse=True)
def _c(enable_custom_integrations): yield

def test_library():
    l=BatteryLibrary.load()
    assert l.find("_TYST11_jeaxp72v","eaxp72v")==("AA",2)
    assert l.find("Apple","iPhone 15")==("Akku",1)
    assert l.find("Nix","x") is None and l.find(None,None) is None
    c=BatteryLibrary([dict(manufacturer="A",model="B",battery_type="AA"),dict(manufacturer="A",model="B",battery_type="AAA"),
      dict(manufacturer="A",model="C",battery_type="AA"),dict(manufacturer="A",model="C",hw_version="2",battery_type="CR2"),dict(manufacturer="A",model="D",battery_type="MANUAL")])
    assert c.find("a","b") is None and c.find("A","C")==("AA",1) and c.find("A","C","","2")==("CR2",1) and c.find("A","D") is None

async def test_flow(hass, hass_client_no_auth):
    o=MockConfigEntry(domain="test"); o.add_to_hass(hass)
    d=dr.async_get(hass); e=er.async_get(hass)
    def add(n,man,mod,val,dom="sensor",uid=None,attrs=None):
        dev=d.async_get_or_create(config_entry_id=o.entry_id,identifiers={("test",n)},name=n,manufacturer=man,model=mod)
        x=e.async_get_or_create(dom,"test",uid or n,device_id=dev.id,original_device_class="battery",suggested_object_id=uid or n,config_entry=o)
        hass.states.async_set(x.entity_id,val,{"device_class":"battery",**(attrs or {})}); return x
    a=add("Tuer","_TYST11_jeaxp72v","eaxp72v","5")
    add("Tuer","_TYST11_jeaxp72v","eaxp72v","on","binary_sensor","tuer_low")
    b=add("Eigen1","Foo","Bar","8"); c=add("Eigen2","Foo","Bar","60")
    add("Zha","Q","Q","100",attrs={"battery_size":"CR2032","battery_quantity":1})
    add("Phone","Apple","iPhone","3"); add("Weg","Foo","Zzz","unavailable")
    hass.states.async_set("sensor.yaml_bat","77",{"device_class":"battery","friendly_name":"Yaml"})
    assert await async_setup_component(hass,"http",{})
    r=await hass.config_entries.flow.async_init("batterien",context={"source":"user"})
    r=await hass.config_entries.flow.async_configure(r["flow_id"],{}); await hass.async_block_till_done()
    assert r["type"]=="create_entry"; entry=r["result"]
    sid=next(x.entity_id for x in e.entities.values() if x.unique_id.endswith("_replace")); shop=next(x.entity_id for x in e.entities.values() if x.unique_id.endswith("_shopping"))
    s=hass.states.get(sid); print(sid,shop,s.state,s.attributes)
    assert s.state=="2" and len(s.attributes["batteries"])==7 and s.attributes["shopping"]=={"AA":2}
    of=hass.config_entries.options
    r=await of.async_init(entry.entry_id); assert r["type"]=="menu" and r["description_placeholders"]=={"total":"7","missing":"4"}, r
    f=r["flow_id"]; r=await of.async_configure(f,{"next_step_id":"battery"})
    r=await of.async_configure(f,{"battery":b.id}); assert r["step_id"]=="edit" and "all_same" in r["data_schema"].schema
    r=await of.async_configure(f,{"type":"AAA","quantity":3,"all_same":True}); assert r["type"]=="menu" and r["description_placeholders"]["missing"]=="2"
    await hass.async_block_till_done(); assert hass.states.get(shop).state=="2× AA, 3× AAA"
    keys=[x["key"] for x in hass.states.get(sid).attributes["batteries"]]
    r=await of.async_configure(f,{"next_step_id":"select"}); r=await of.async_configure(f,{"visible":[k for k in keys if k!=a.id]})
    assert r["type"]=="menu" and entry.options["batteries"][a.id]=={"hidden":True}
    # Typ ändern lässt die Auswahl unverändert
    r=await of.async_configure(f,{"next_step_id":"battery"}); r=await of.async_configure(f,{"battery":a.id})
    r=await of.async_configure(f,{"type":"AA","quantity":2}); assert entry.options["batteries"][a.id]=={"hidden":True}
    r=await of.async_configure(f,{"next_step_id":"limits"}); r=await of.async_configure(f,{"empty_below":60}); assert r["type"]=="menu"
    r=await of.async_configure(f,{"next_step_id":"finish"}); assert r["type"]=="create_entry"
    await hass.async_block_till_done()
    assert hass.states.get(shop).state=="6× AAA"
    hass.states.async_set(b.entity_id,"100",{"device_class":"battery"}); await hass.async_block_till_done()
    assert hass.states.get(shop).state=="3× AAA"
    add("Neu","_TYST11_jeaxp72v","eaxp72v","1"); await hass.async_block_till_done()
    assert hass.states.get(shop).state=="2× AA, 3× AAA"
    resp=await (await hass_client_no_auth()).get("/batterien_static/batterie-karte.js?v=2.0.0"); assert resp.status==200 and "BatterieKarte" in await resp.text()
    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
    assert any("batterie-karte" in u for u in hass.data[DATA_EXTRA_MODULE_URL].urls)
    assert await hass.config_entries.async_unload(entry.entry_id)
