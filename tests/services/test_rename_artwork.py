async def test_rename_updates_the_sensor_right_away(
    hass, call_action, setup_integration
):
    await call_action(
        "rename_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "content_id": "MY_F0004",
            "name": "  Sunset over the bay  ",
        },
    )
    state = hass.states.get("sensor.living_room_tv_current_artwork")
    assert state.state == "Sunset over the bay"
    assert state.attributes["content_id"] == "MY_F0004"


async def test_blank_rename_goes_back_to_the_content_id(
    hass, call_action, setup_integration
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0004", "Sunset")
    await call_action(
        "rename_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "content_id": "MY_F0004",
            "name": " ",
        },
    )
    assert names.get("MY_F0004") is None
    assert hass.states.get("sensor.living_room_tv_current_artwork").state == "MY_F0004"
