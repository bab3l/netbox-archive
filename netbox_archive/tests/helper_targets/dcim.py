from typing import Callable

from dcim.models import (
    Cable,
    CableTermination,
    ConsolePort,
    ConsolePortTemplate,
    ConsoleServerPort,
    ConsoleServerPortTemplate,
    Device,
    DeviceBay,
    DeviceBayTemplate,
    DeviceRole,
    DeviceType,
    FrontPort,
    FrontPortTemplate,
    Interface,
    InterfaceTemplate,
    InventoryItem,
    InventoryItemRole,
    InventoryItemTemplate,
    Location,
    Manufacturer,
    Module,
    ModuleBay,
    ModuleBayTemplate,
    ModuleType,
    Platform,
    PowerFeed,
    PowerOutlet,
    PowerOutletTemplate,
    PowerPanel,
    PowerPort,
    PowerPortTemplate,
    Rack,
    RackReservation,
    RackRole,
    RackType,
    RearPort,
    RearPortTemplate,
    Region,
    Site,
    SiteGroup,
    VirtualChassis,
    VirtualDeviceContext,
)

from netbox_archive.tests.helpers import (
    DeleteTarget,
    combine_dependencies,
    dependent_factory,
    device_dependency,
    device_role_dependency,
    device_type_dependency,
    indexed_slug,
    indexed_text,
    manufacturer_dependency,
    named_slug_factory,
    rack_role_dependency,
    site_dependency,
    slugged_factory,
    user_dependency,
)


def front_port_factory() -> Callable[[int], object]:
    def factory(index: int):
        rear_port = dependent_factory(
            RearPort,
            dependencies=device_dependency(),
            name="Rear0",
            type="8p8c",
            positions=1,
        )(index)
        return FrontPort.objects.create(
            device=rear_port.device,
            name="Front0",
            type="8p8c",
            rear_port=rear_port,
            rear_port_position=1,
        )

    return factory


def module_factory() -> Callable[[int], object]:
    def factory(index: int):
        module_bay = dependent_factory(
            ModuleBay,
            dependencies=device_dependency(),
            name="ModuleBay1",
        )(index)
        module_type = dependent_factory(
            ModuleType,
            dependencies=manufacturer_dependency(
                name_prefix="Coverage Module Manufacturer",
                slug_prefix="coverage-module-manufacturer",
            ),
            model=indexed_text("Coverage Module Type"),
        )(index)
        return Module.objects.create(
            device=module_bay.device,
            module_bay=module_bay,
            module_type=module_type,
        )

    return factory


def front_port_template_factory() -> Callable[[int], object]:
    def factory(index: int):
        rear_port = dependent_factory(
            RearPortTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Front Port Template Device Type",
                slug_prefix="coverage-front-port-template-device-type",
                manufacturer_name_prefix="Coverage Front Port Template Manufacturer",
                manufacturer_slug_prefix="coverage-front-port-template-manufacturer",
            ),
            name="Rear0",
            type="8p8c",
            positions=1,
        )(index)
        return FrontPortTemplate.objects.create(
            device_type=rear_port.device_type,
            name="Front0",
            type="8p8c",
            rear_port=rear_port,
            rear_port_position=1,
        )

    return factory


def power_outlet_template_factory() -> Callable[[int], object]:
    def factory(index: int):
        power_port = dependent_factory(
            PowerPortTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Power Outlet Template Device Type",
                slug_prefix="coverage-power-outlet-template-device-type",
                manufacturer_name_prefix="Coverage Power Outlet Template Manufacturer",
                manufacturer_slug_prefix="coverage-power-outlet-template-manufacturer",
            ),
            name="Power0",
        )(index)
        return PowerOutletTemplate.objects.create(
            device_type=power_port.device_type,
            name="PowerOutlet0",
            power_port=power_port,
        )

    return factory


def cable_factory() -> Callable[[int], object]:
    def factory(index: int):
        interface_a = dependent_factory(
            Interface,
            dependencies=device_dependency(),
            name="Ethernet1",
        )(index)
        interface_b = dependent_factory(
            Interface,
            dependencies={
                "device": dependent_factory(
                    Device,
                    dependencies=combine_dependencies(
                        device_type_dependency(
                            model_prefix="Coverage Cable Peer Device Type",
                            slug_prefix="coverage-cable-peer-device-type",
                            manufacturer_name_prefix="Coverage Cable Peer Manufacturer",
                            manufacturer_slug_prefix="coverage-cable-peer-manufacturer",
                        ),
                        device_role_dependency(
                            name_prefix="Coverage Cable Peer Role",
                            slug_prefix="coverage-cable-peer-role",
                        ),
                        site_dependency(
                            name_prefix="Coverage Cable Peer Site",
                            slug_prefix="coverage-cable-peer-site",
                        ),
                    ),
                    name=indexed_slug("coverage-cable-peer-device"),
                )
            },
            name="Ethernet1",
        )(index)
        cable = Cable()
        cable.a_terminations = [interface_a]
        cable.b_terminations = [interface_b]
        cable.save()
        return cable

    return factory


def cable_termination_factory(*, cable_end: str = "A") -> Callable[[int], object]:
    def factory(index: int):
        cable = cable_factory()(index)
        return CableTermination.objects.get(cable=cable, cable_end=cable_end)

    return factory


DCIM_DELETE_TARGETS = (
    DeleteTarget(
        domain="dcim",
        label="Site",
        delete_permission="dcim.delete_site",
        detail_viewname="dcim-api:site-detail",
        create_instance=named_slug_factory(
            Site,
            name_prefix="Coverage Site",
            slug_prefix="coverage-site",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="Region",
        delete_permission="dcim.delete_region",
        detail_viewname="dcim-api:region-detail",
        create_instance=named_slug_factory(
            Region,
            name_prefix="Coverage Region",
            slug_prefix="coverage-region",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="SiteGroup",
        delete_permission="dcim.delete_sitegroup",
        detail_viewname="dcim-api:sitegroup-detail",
        create_instance=named_slug_factory(
            SiteGroup,
            name_prefix="Coverage Site Group",
            slug_prefix="coverage-site-group",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="Manufacturer",
        delete_permission="dcim.delete_manufacturer",
        detail_viewname="dcim-api:manufacturer-detail",
        create_instance=named_slug_factory(
            Manufacturer,
            name_prefix="Coverage Manufacturer",
            slug_prefix="coverage-manufacturer",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="DeviceRole",
        delete_permission="dcim.delete_devicerole",
        detail_viewname="dcim-api:devicerole-detail",
        create_instance=named_slug_factory(
            DeviceRole,
            name_prefix="Coverage Device Role",
            slug_prefix="coverage-device-role",
            color="ff0000",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="DeviceType",
        delete_permission="dcim.delete_devicetype",
        detail_viewname="dcim-api:devicetype-detail",
        create_instance=slugged_factory(
            DeviceType,
            label_field="model",
            label_prefix="Coverage Device Type",
            slug_prefix="coverage-device-type",
            dependencies=manufacturer_dependency(
                name_prefix="Coverage DeviceType Manufacturer",
                slug_prefix="coverage-devicetype-manufacturer",
            ),
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="RackRole",
        delete_permission="dcim.delete_rackrole",
        detail_viewname="dcim-api:rackrole-detail",
        create_instance=named_slug_factory(
            RackRole,
            name_prefix="Coverage Rack Role",
            slug_prefix="coverage-rack-role",
            color="00ff00",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="RackType",
        delete_permission="dcim.delete_racktype",
        detail_viewname="dcim-api:racktype-detail",
        create_instance=slugged_factory(
            RackType,
            label_field="model",
            label_prefix="Coverage Rack Type",
            slug_prefix="coverage-rack-type",
            dependencies=manufacturer_dependency(
                name_prefix="Coverage RackType Manufacturer",
                slug_prefix="coverage-racktype-manufacturer",
            ),
            u_height=42,
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="Platform",
        delete_permission="dcim.delete_platform",
        detail_viewname="dcim-api:platform-detail",
        create_instance=named_slug_factory(
            Platform,
            name_prefix="Coverage Platform",
            slug_prefix="coverage-platform",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="InventoryItemRole",
        delete_permission="dcim.delete_inventoryitemrole",
        detail_viewname="dcim-api:inventoryitemrole-detail",
        create_instance=named_slug_factory(
            InventoryItemRole,
            name_prefix="Coverage Inventory Item Role",
            slug_prefix="coverage-inventory-item-role",
            color="0000ff",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="Location",
        delete_permission="dcim.delete_location",
        detail_viewname="dcim-api:location-detail",
        create_instance=slugged_factory(
            Location,
            label_prefix="Coverage Location",
            slug_prefix="coverage-location",
            dependencies=site_dependency(),
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="Device",
        delete_permission="dcim.delete_device",
        detail_viewname="dcim-api:device-detail",
        create_instance=dependent_factory(
            Device,
            dependencies=combine_dependencies(
                device_type_dependency(),
                device_role_dependency(),
                site_dependency(
                    name_prefix="Coverage Device Site",
                    slug_prefix="coverage-device-site",
                ),
            ),
            name=indexed_slug("coverage-device"),
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="DeviceBay",
        delete_permission="dcim.delete_devicebay",
        detail_viewname="dcim-api:devicebay-detail",
        create_instance=dependent_factory(
            DeviceBay,
            dependencies=device_dependency(),
            name="Bay1",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="DeviceBayTemplate",
        delete_permission="dcim.delete_devicebaytemplate",
        detail_viewname="dcim-api:devicebaytemplate-detail",
        create_instance=dependent_factory(
            DeviceBayTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Device Bay Template Device Type",
                slug_prefix="coverage-device-bay-template-device-type",
                manufacturer_name_prefix="Coverage Device Bay Template Manufacturer",
                manufacturer_slug_prefix="coverage-device-bay-template-manufacturer",
            ),
            name="Bay1",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="Cable",
        delete_permission="dcim.delete_cable",
        detail_viewname="dcim-api:cable-detail",
        create_instance=cable_factory(),
    ),
    DeleteTarget(
        domain="dcim",
        label="CableTermination",
        delete_permission="dcim.delete_cabletermination",
        detail_viewname="dcim-api:cabletermination-detail",
        create_instance=cable_termination_factory(),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="Interface",
        delete_permission="dcim.delete_interface",
        detail_viewname="dcim-api:interface-detail",
        create_instance=dependent_factory(
            Interface,
            dependencies=device_dependency(),
            name="Ethernet1",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="InterfaceTemplate",
        delete_permission="dcim.delete_interfacetemplate",
        detail_viewname="dcim-api:interfacetemplate-detail",
        create_instance=dependent_factory(
            InterfaceTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Interface Template Device Type",
                slug_prefix="coverage-interface-template-device-type",
                manufacturer_name_prefix="Coverage Interface Template Manufacturer",
                manufacturer_slug_prefix="coverage-interface-template-manufacturer",
            ),
            name="Ethernet1",
            type="1000base-t",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="InventoryItem",
        delete_permission="dcim.delete_inventoryitem",
        detail_viewname="dcim-api:inventoryitem-detail",
        create_instance=dependent_factory(
            InventoryItem,
            dependencies=device_dependency(),
            name="Inventory 1",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="InventoryItemTemplate",
        delete_permission="dcim.delete_inventoryitemtemplate",
        detail_viewname="dcim-api:inventoryitemtemplate-detail",
        create_instance=dependent_factory(
            InventoryItemTemplate,
            dependencies=combine_dependencies(
                device_type_dependency(
                    model_prefix="Coverage Inventory Template Device Type",
                    slug_prefix="coverage-inventory-template-device-type",
                    manufacturer_name_prefix="Coverage Inventory Template Manufacturer",
                    manufacturer_slug_prefix="coverage-inventory-template-manufacturer",
                ),
                {
                    "role": named_slug_factory(
                        InventoryItemRole,
                        name_prefix="Coverage Inventory Template Role",
                        slug_prefix="coverage-inventory-template-role",
                        color="0000ff",
                    )
                },
            ),
            name="Inventory1",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="ConsolePort",
        delete_permission="dcim.delete_consoleport",
        detail_viewname="dcim-api:consoleport-detail",
        create_instance=dependent_factory(
            ConsolePort,
            dependencies=device_dependency(),
            name="Console0",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="ConsolePortTemplate",
        delete_permission="dcim.delete_consoleporttemplate",
        detail_viewname="dcim-api:consoleporttemplate-detail",
        create_instance=dependent_factory(
            ConsolePortTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Console Port Template Device Type",
                slug_prefix="coverage-console-port-template-device-type",
                manufacturer_name_prefix="Coverage Console Port Template Manufacturer",
                manufacturer_slug_prefix="coverage-console-port-template-manufacturer",
            ),
            name="Console0",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="ConsoleServerPort",
        delete_permission="dcim.delete_consoleserverport",
        detail_viewname="dcim-api:consoleserverport-detail",
        create_instance=dependent_factory(
            ConsoleServerPort,
            dependencies=device_dependency(),
            name="ConsoleServer0",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="ConsoleServerPortTemplate",
        delete_permission="dcim.delete_consoleserverporttemplate",
        detail_viewname="dcim-api:consoleserverporttemplate-detail",
        create_instance=dependent_factory(
            ConsoleServerPortTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Console Server Port Template Device Type",
                slug_prefix="coverage-console-server-port-template-device-type",
                manufacturer_name_prefix="Coverage Console Server Port Template Manufacturer",
                manufacturer_slug_prefix="coverage-console-server-port-template-manufacturer",
            ),
            name="ConsoleServer0",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="PowerPort",
        delete_permission="dcim.delete_powerport",
        detail_viewname="dcim-api:powerport-detail",
        create_instance=dependent_factory(
            PowerPort,
            dependencies=device_dependency(),
            name="Power0",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="PowerPortTemplate",
        delete_permission="dcim.delete_powerporttemplate",
        detail_viewname="dcim-api:powerporttemplate-detail",
        create_instance=dependent_factory(
            PowerPortTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Power Port Template Device Type",
                slug_prefix="coverage-power-port-template-device-type",
                manufacturer_name_prefix="Coverage Power Port Template Manufacturer",
                manufacturer_slug_prefix="coverage-power-port-template-manufacturer",
            ),
            name="Power0",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="PowerOutlet",
        delete_permission="dcim.delete_poweroutlet",
        detail_viewname="dcim-api:poweroutlet-detail",
        create_instance=dependent_factory(
            PowerOutlet,
            dependencies=device_dependency(),
            name="PowerOutlet0",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="PowerOutletTemplate",
        delete_permission="dcim.delete_poweroutlettemplate",
        detail_viewname="dcim-api:poweroutlettemplate-detail",
        create_instance=power_outlet_template_factory(),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="ModuleBay",
        delete_permission="dcim.delete_modulebay",
        detail_viewname="dcim-api:modulebay-detail",
        create_instance=dependent_factory(
            ModuleBay,
            dependencies=device_dependency(),
            name="ModuleBay1",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="ModuleBayTemplate",
        delete_permission="dcim.delete_modulebaytemplate",
        detail_viewname="dcim-api:modulebaytemplate-detail",
        create_instance=dependent_factory(
            ModuleBayTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Module Bay Template Device Type",
                slug_prefix="coverage-module-bay-template-device-type",
                manufacturer_name_prefix="Coverage Module Bay Template Manufacturer",
                manufacturer_slug_prefix="coverage-module-bay-template-manufacturer",
            ),
            name="ModuleBay1",
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="ModuleType",
        delete_permission="dcim.delete_moduletype",
        detail_viewname="dcim-api:moduletype-detail",
        create_instance=dependent_factory(
            ModuleType,
            dependencies=manufacturer_dependency(
                name_prefix="Coverage ModuleType Manufacturer",
                slug_prefix="coverage-moduletype-manufacturer",
            ),
            model=indexed_text("Coverage Module Type"),
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="Module",
        delete_permission="dcim.delete_module",
        detail_viewname="dcim-api:module-detail",
        create_instance=module_factory(),
    ),
    DeleteTarget(
        domain="dcim",
        label="Rack",
        delete_permission="dcim.delete_rack",
        detail_viewname="dcim-api:rack-detail",
        create_instance=dependent_factory(
            Rack,
            dependencies=combine_dependencies(
                site_dependency(
                    name_prefix="Coverage Rack Site",
                    slug_prefix="coverage-rack-site",
                ),
                rack_role_dependency(
                    name_prefix="Coverage Rack Role",
                    slug_prefix="coverage-rack-role",
                ),
            ),
            name=indexed_text("Coverage Rack"),
            u_height=42,
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="RackReservation",
        delete_permission="dcim.delete_rackreservation",
        detail_viewname="dcim-api:rackreservation-detail",
        create_instance=dependent_factory(
            RackReservation,
            dependencies=combine_dependencies(
                {
                    "rack": dependent_factory(
                        Rack,
                        dependencies=combine_dependencies(
                            site_dependency(
                                name_prefix="Coverage Reservation Rack Site",
                                slug_prefix="coverage-reservation-rack-site",
                            ),
                            rack_role_dependency(
                                name_prefix="Coverage Reservation Rack Role",
                                slug_prefix="coverage-reservation-rack-role",
                            ),
                        ),
                        name=indexed_text("Coverage Reservation Rack"),
                        u_height=42,
                    )
                },
                user_dependency(username_prefix="coverage-rack-reservation-user"),
            ),
            units=lambda index: [1],
            description=indexed_text("Coverage Rack Reservation"),
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="RearPort",
        delete_permission="dcim.delete_rearport",
        detail_viewname="dcim-api:rearport-detail",
        create_instance=dependent_factory(
            RearPort,
            dependencies=device_dependency(),
            name="Rear0",
            type="8p8c",
            positions=1,
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="RearPortTemplate",
        delete_permission="dcim.delete_rearporttemplate",
        detail_viewname="dcim-api:rearporttemplate-detail",
        create_instance=dependent_factory(
            RearPortTemplate,
            dependencies=device_type_dependency(
                model_prefix="Coverage Rear Port Template Device Type",
                slug_prefix="coverage-rear-port-template-device-type",
                manufacturer_name_prefix="Coverage Rear Port Template Manufacturer",
                manufacturer_slug_prefix="coverage-rear-port-template-manufacturer",
            ),
            name="Rear0",
            type="8p8c",
            positions=1,
        ),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="FrontPort",
        delete_permission="dcim.delete_frontport",
        detail_viewname="dcim-api:frontport-detail",
        create_instance=front_port_factory(),
    ),
    DeleteTarget(
        domain="dcim",
        label="FrontPortTemplate",
        delete_permission="dcim.delete_frontporttemplate",
        detail_viewname="dcim-api:frontporttemplate-detail",
        create_instance=front_port_template_factory(),
        expects_cascaded_journal_archive=False,
    ),
    DeleteTarget(
        domain="dcim",
        label="VirtualDeviceContext",
        delete_permission="dcim.delete_virtualdevicecontext",
        detail_viewname="dcim-api:virtualdevicecontext-detail",
        create_instance=dependent_factory(
            VirtualDeviceContext,
            dependencies=device_dependency(),
            name="VDC1",
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="PowerPanel",
        delete_permission="dcim.delete_powerpanel",
        detail_viewname="dcim-api:powerpanel-detail",
        create_instance=dependent_factory(
            PowerPanel,
            dependencies=site_dependency(
                name_prefix="Coverage Power Panel Site",
                slug_prefix="coverage-power-panel-site",
            ),
            name=indexed_text("Coverage Power Panel"),
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="PowerFeed",
        delete_permission="dcim.delete_powerfeed",
        detail_viewname="dcim-api:powerfeed-detail",
        create_instance=dependent_factory(
            PowerFeed,
            dependencies=combine_dependencies(
                {
                    "power_panel": dependent_factory(
                        PowerPanel,
                        dependencies=site_dependency(
                            name_prefix="Coverage Power Feed Site",
                            slug_prefix="coverage-power-feed-site",
                        ),
                        name=indexed_text("Coverage Power Feed Panel"),
                    )
                },
                {
                    "rack": dependent_factory(
                        Rack,
                        dependencies=combine_dependencies(
                            site_dependency(
                                name_prefix="Coverage Power Feed Rack Site",
                                slug_prefix="coverage-power-feed-rack-site",
                            ),
                            rack_role_dependency(
                                name_prefix="Coverage Power Feed Rack Role",
                                slug_prefix="coverage-power-feed-rack-role",
                            ),
                        ),
                        name=indexed_text("Coverage Power Feed Rack"),
                        u_height=42,
                    )
                },
            ),
            name=indexed_text("Coverage Power Feed"),
            type="primary",
            supply="ac",
            phase="single-phase",
            voltage=120,
            amperage=15,
        ),
    ),
    DeleteTarget(
        domain="dcim",
        label="VirtualChassis",
        delete_permission="dcim.delete_virtualchassis",
        detail_viewname="dcim-api:virtualchassis-detail",
        create_instance=dependent_factory(
            VirtualChassis,
            dependencies={
                "master": dependent_factory(
                    Device,
                    dependencies=combine_dependencies(
                        device_type_dependency(
                            model_prefix="Coverage Virtual Chassis Device Type",
                            slug_prefix="coverage-virtual-chassis-device-type",
                            manufacturer_name_prefix="Coverage Virtual Chassis Manufacturer",
                            manufacturer_slug_prefix="coverage-virtual-chassis-manufacturer",
                        ),
                        device_role_dependency(
                            name_prefix="Coverage Virtual Chassis Role",
                            slug_prefix="coverage-virtual-chassis-role",
                        ),
                        site_dependency(
                            name_prefix="Coverage Virtual Chassis Site",
                            slug_prefix="coverage-virtual-chassis-site",
                        ),
                    ),
                    name=indexed_slug("coverage-virtual-chassis-device"),
                )
            },
            name=indexed_text("Coverage Virtual Chassis"),
        ),
    ),
)
