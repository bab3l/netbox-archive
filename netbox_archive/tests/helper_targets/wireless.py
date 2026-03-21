from typing import Callable

from dcim.models import Device, Interface
from wireless.models import WirelessLAN, WirelessLANGroup, WirelessLink

from netbox_archive.tests.helpers import (
    DeleteTarget,
    combine_dependencies,
    create_factory,
    dependent_factory,
    device_dependency,
    device_role_dependency,
    device_type_dependency,
    indexed_slug,
    indexed_text,
    named_slug_factory,
    site_dependency,
)


def wireless_link_factory() -> Callable[[int], object]:
    def factory(index: int):
        interface_a = dependent_factory(
            Interface,
            dependencies=device_dependency(),
            name="wlan0",
            type="ieee802.11ac",
        )(index)
        interface_b = dependent_factory(
            Interface,
            dependencies={
                "device": dependent_factory(
                    Device,
                    dependencies=combine_dependencies(
                        device_type_dependency(
                            model_prefix="Coverage Wireless Peer Device Type",
                            slug_prefix="coverage-wireless-peer-device-type",
                            manufacturer_name_prefix="Coverage Wireless Peer Manufacturer",
                            manufacturer_slug_prefix="coverage-wireless-peer-manufacturer",
                        ),
                        device_role_dependency(
                            name_prefix="Coverage Wireless Peer Role",
                            slug_prefix="coverage-wireless-peer-role",
                        ),
                        site_dependency(
                            name_prefix="Coverage Wireless Peer Site",
                            slug_prefix="coverage-wireless-peer-site",
                        ),
                    ),
                    name=indexed_slug("coverage-wireless-peer-device"),
                )
            },
            name="wlan0",
            type="ieee802.11ac",
        )(index)
        return WirelessLink.objects.create(
            interface_a=interface_a,
            interface_b=interface_b,
            ssid=f"Coverage Wireless Link {index}",
        )

    return factory


WIRELESS_DELETE_TARGETS = (
    DeleteTarget(
        domain="wireless",
        label="WirelessLANGroup",
        delete_permission="wireless.delete_wirelesslangroup",
        detail_viewname="wireless-api:wirelesslangroup-detail",
        create_instance=named_slug_factory(
            WirelessLANGroup,
            name_prefix="Coverage WLAN Group",
            slug_prefix="coverage-wlan-group",
        ),
    ),
    DeleteTarget(
        domain="wireless",
        label="WirelessLAN",
        delete_permission="wireless.delete_wirelesslan",
        detail_viewname="wireless-api:wirelesslan-detail",
        create_instance=create_factory(
            WirelessLAN,
            ssid=indexed_text("Coverage WLAN"),
        ),
    ),
    DeleteTarget(
        domain="wireless",
        label="WirelessLink",
        delete_permission="wireless.delete_wirelesslink",
        detail_viewname="wireless-api:wirelesslink-detail",
        create_instance=wireless_link_factory(),
    ),
)
