from dcim.models import Site
from vpn.models import (
    IKEPolicy,
    IKEProposal,
    IPSecPolicy,
    IPSecProfile,
    IPSecProposal,
    L2VPN,
    L2VPNTermination,
    TunnelGroup,
    TunnelTermination,
)

from netbox_archive.tests.helpers import (
    DeleteTarget,
    combine_dependencies,
    create_factory,
    dependent_factory,
    ike_policy_dependency,
    indexed_text,
    ipsec_policy_dependency,
    l2vpn_dependency,
    named_factory,
    named_slug_factory,
    outside_ip_dependency,
    site_termination_dependency,
    tunnel_dependency,
)


VPN_DELETE_TARGETS = (
    DeleteTarget(
        domain="vpn",
        label="IKEPolicy",
        delete_permission="vpn.delete_ikepolicy",
        detail_viewname="vpn-api:ikepolicy-detail",
        create_instance=named_factory(
            IKEPolicy,
            prefix="Coverage IKE Policy",
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="IKEProposal",
        delete_permission="vpn.delete_ikeproposal",
        detail_viewname="vpn-api:ikeproposal-detail",
        create_instance=create_factory(
            IKEProposal,
            name=indexed_text("Coverage IKE Proposal"),
            authentication_method="pre-shared-key",
            encryption_algorithm="aes-128-cbc",
            authentication_algorithm="sha1",
            group=14,
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="IPSecPolicy",
        delete_permission="vpn.delete_ipsecpolicy",
        detail_viewname="vpn-api:ipsecpolicy-detail",
        create_instance=named_factory(
            IPSecPolicy,
            prefix="Coverage IPSec Policy",
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="IPSecProfile",
        delete_permission="vpn.delete_ipsecprofile",
        detail_viewname="vpn-api:ipsecprofile-detail",
        create_instance=dependent_factory(
            IPSecProfile,
            dependencies=combine_dependencies(
                ike_policy_dependency(),
                ipsec_policy_dependency(),
            ),
            name=indexed_text("Coverage IPSec Profile"),
            mode="tunnel",
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="IPSecProposal",
        delete_permission="vpn.delete_ipsecproposal",
        detail_viewname="vpn-api:ipsecproposal-detail",
        create_instance=create_factory(
            IPSecProposal,
            name=indexed_text("Coverage IPSec Proposal"),
            encryption_algorithm="aes-128-cbc",
            authentication_algorithm="hmac-sha1-96",
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="L2VPN",
        delete_permission="vpn.delete_l2vpn",
        detail_viewname="vpn-api:l2vpn-detail",
        create_instance=named_slug_factory(
            L2VPN,
            name_prefix="Coverage L2VPN",
            slug_prefix="coverage-l2vpn",
            type="vpws",
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="L2VPNTermination",
        delete_permission="vpn.delete_l2vpntermination",
        detail_viewname="vpn-api:l2vpntermination-detail",
        create_instance=dependent_factory(
            L2VPNTermination,
            dependencies=combine_dependencies(
                l2vpn_dependency(),
                {
                    "assigned_object": named_slug_factory(
                        Site,
                        name_prefix="Coverage L2VPN Site",
                        slug_prefix="coverage-l2vpn-site",
                    )
                },
            ),
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="Tunnel",
        delete_permission="vpn.delete_tunnel",
        detail_viewname="vpn-api:tunnel-detail",
        create_instance=tunnel_dependency()["tunnel"],
    ),
    DeleteTarget(
        domain="vpn",
        label="TunnelGroup",
        delete_permission="vpn.delete_tunnelgroup",
        detail_viewname="vpn-api:tunnelgroup-detail",
        create_instance=named_slug_factory(
            TunnelGroup,
            name_prefix="Coverage Tunnel Group",
            slug_prefix="coverage-tunnel-group",
        ),
    ),
    DeleteTarget(
        domain="vpn",
        label="TunnelTermination",
        delete_permission="vpn.delete_tunneltermination",
        detail_viewname="vpn-api:tunneltermination-detail",
        create_instance=dependent_factory(
            TunnelTermination,
            dependencies=combine_dependencies(
                tunnel_dependency(),
                site_termination_dependency(),
                outside_ip_dependency(),
            ),
        ),
        expects_cascaded_journal_archive=False,
    ),
)
