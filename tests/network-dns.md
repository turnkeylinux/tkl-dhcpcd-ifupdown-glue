# Static DNS regression

Run the package tests with:

```sh
python3 -m unittest discover -s tests -v
```

The resolver executor tests cover the ifupdown-ng environment, IPv4/IPv6 DNS
values, optional resolver fields, removal, empty replacement, unrelated phases
and resolver-command failure. The package must install
`/usr/libexec/ifupdown-ng/dns` with mode 0755.

## Guest regression

Use a disposable VM and its console. This test changes the guest's primary
network configuration. Start with the delivered dual-stack interface stanzas
on a working DHCP network. Record the image digest, package versions and
`/etc/network/interfaces`, then run the networking function used by Confconsole:

```python
import sys
sys.path.insert(0, "/usr/lib/confconsole")
import ifutil

address, mask, gateway, resolvers = ifutil.get_ipconf("eth0", True)
print(address, mask, gateway, resolvers)
# Select an unused address appropriate to this guest's network.
print(ifutil.set_static("eth0", "10.0.2.16", mask, gateway, resolvers))
```

Check the assigned address and route, `/etc/resolv.conf`, `resolvconf -l`, a
DNS lookup, and an HTTPS request to a known reachable service. The retained
resolvers must appear in the active configuration. A successful return value
alone is insufficient. Repeat with explicit resolver values, reapply the
settings, and reboot. Verify `networking.service` succeeds after reboot.

Use `ifutil.set_dhcp("eth0")` to return to DHCP. Confirm the static
`eth0.inet` contribution disappears while the DHCP resolver works.
Exercise an empty DNS contribution and interface-down cleanup independently.
IPv6 addresses in resolver data are covered by the executor test; a dual-stack
network is required to establish actual IPv6 resolver reachability.

Configure different nameservers in separate `inet` and `inet6` stanzas for one
interface. Bring it up with the real `ifup` command and verify that both servers
appear in its resolvconf contribution. Repeat with the stanza order reversed,
the singular `dns-nameserver` spelling and an alternate file selected with
`ifup -i`. The native query must read that selected file. Verify interface-down
cleanup preserves other interfaces' resolver records, then reboot and read back
the configured address and both servers.

This case catches a second ifupdown-ng compatibility difference: the executor's
environment retains only the last occurrence of a resolver option. A test that
places IPv4 and IPv6 server addresses in one stanza cannot detect that loss.

## Why the native executor is needed

The v19 stack uses ifupdown-ng 0.12.1-7, whose legacy-hook environment omits
`ADDRFAM`. Debian resolvconf 1.94 checks that variable before registering static
DNS. The new native executor bridges the existing interface options to
resolvconf and removes only its own interface contribution on teardown.

The maintained traditional `ifupdown` package was trialed as an alternative.
It restored static DNS, but the shipped DHCPv6 stanza then failed with
`No DHCPv6 client software found!` when using dhcpcd-base. Keeping the existing
network stack avoids a wider DHCP client/configuration migration.

## Recorded diagnostic run

The November 2026 incident fixture uses the published PrestaShop PVE root with
SHA-256 `52611b7836aebf57503d4c1cb6a678188b1f68e73e77195f5ae35f9ee91eeae0`
in QEMU TCG with Debian kernel 6.12.115+deb13.1-amd64. Serial console access and
masked firstboot are diagnostic instrumentation. This is networking regression
evidence; release acceptance also needs the supported image's normal setup.

Detailed results and command logs are retained by the TurnKey orchestration
repository in `reports/prestashop-qa-2026-11-06/network-runtime.md` and the
QA host's `/home/admin/qa-network-20261106` directory. Preserve the failing
baseline and rejected package-swap results alongside the corrected run.

## Static and dynamic resolver coexistence

In a disposable guest with Debian resolvconf installed, run the source-tree
integration test as root:

```sh
sudo tests/resolvconf-priority.sh /usr/libexec/ifupdown-ng/dns
```

It temporarily registers distinct static, DHCP and DHCPv6 resolver records.
The static resolver must lead the generated resolver list, remain present when
three dynamic entries compete for libc's three slots, and disappear on teardown
without removing either dynamic record. Cleanup restores the previous resolver
file. Use a guest because the test briefly changes its active resolver list.

The executor uses the established `.inet` contribution name to retain Debian's
existing static-before-DHCP ordering. An arbitrary new suffix sorts into the
catch-all group, allowing dynamic records to displace configured DNS entirely.
This integration test exercises actual resolvconf ordering with both address
families; it does not establish live DHCPv6 acquisition or IPv6 reachability.
