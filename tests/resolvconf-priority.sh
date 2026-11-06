#!/bin/sh
# Run as root in a disposable guest: briefly changes its active resolver list.
set -eu

executor=${1:-/usr/libexec/ifupdown-ng/dns}
interface=eth999999
records=/run/resolvconf/interface
test "$(id -u)" = 0
for suffix in dhcp dhcp6 inet ifupdown-ng; do
    test ! -e "$records/$interface.$suffix"
done

work=$(mktemp -d)
cp /etc/resolv.conf "$work/before"
cleanup() {
    status=$?
    trap - EXIT HUP INT TERM
    for suffix in dhcp dhcp6 inet ifupdown-ng; do
        resolvconf -d "$interface.$suffix" || status=1
    done
    cmp /etc/resolv.conf "$work/before" || status=1
    rm -rf "$work"
    exit "$status"
}
trap cleanup EXIT HUP INT TERM

# Three dynamically learned addresses can consume libc's whole resolver list.
printf 'nameserver 192.0.2.53\n' | resolvconf -a "$interface.dhcp"
printf 'nameserver 2001:db8::53\nnameserver 2001:db8::54\n' |
    resolvconf -a "$interface.dhcp6"
cp "$records/$interface.dhcp" "$work/dhcp"
cp "$records/$interface.dhcp6" "$work/dhcp6"

env -u ADDRFAM PHASE=up IFACE="$interface" \
    IF_DNS_NAMESERVERS=192.0.2.250 "$executor"
printf 'Resolver order with static and DHCP/DHCPv6 records:\n'
resolvconf -i
cat /etc/resolv.conf
test "$(sed -n 's/^nameserver //p' /etc/resolv.conf | head -n 1)" = 192.0.2.250
cmp "$records/$interface.dhcp" "$work/dhcp"
cmp "$records/$interface.dhcp6" "$work/dhcp6"

env -u ADDRFAM PHASE=down IFACE="$interface" "$executor"
test ! -e "$records/$interface.inet"
test ! -e "$records/$interface.ifupdown-ng"
cmp "$records/$interface.dhcp" "$work/dhcp"
cmp "$records/$interface.dhcp6" "$work/dhcp6"
! grep -q '^nameserver 192\.0\.2\.250$' /etc/resolv.conf
printf 'PASS: static resolver priority; DHCP records preserved on up/down\n'
