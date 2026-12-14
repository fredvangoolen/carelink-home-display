# Taking the set along: plan A and plan B

Away from home two things can fail: the Pi does not know the WiFi, and the
display does not know it either, or joins it and cannot reach the Pi. Three
features, split over firmware and appliance, cover this as one design.

| | What | Where |
|---|---|---|
| **Setup hotspot** | gets the Pi onto a new WiFi with a phone | `appliance/setup-ap/` |
| **Plan A** | the display reaches the proxy over the local WiFi | firmware slots 0 and 1 |
| **Plan B** | the display reaches the proxy over the Pi's hotspot `carelink-travel` | firmware slot 2, `appliance/travel-ap/`, `GET /carelink/fallback` |

## On a trip

1. **Plug the Pi in.** With no network for 90 s it raises `<hostname>-setup`
   for 5 minutes: scan the label, pick the WiFi, give its password.
2. **The Pi runs `carelink-travel`** (WPA2, 10.43.0.1) next to its own WiFi,
   always, at home too.
3. **The display** finds no plan A network that reaches the proxy and
   switches to plan B within the same wake. It retries plan A hourly. A
   display that wakes before the hotspot is up looks again after 1, 2, 3
   and 5 minutes.

Nobody configures the display: it learned the hotspot's password at home.
After a cold boot and daily, over plan A and only after the proxy
answered, it reads `/carelink/fallback` (`{"ssid": ..., "psk": ...}` or 404)
and updates slot 2. A re-provisioned Pi's new password therefore arrives at
home, not on the trip. That JSON is a contract between `proxy/` and
`firmware/`: change both or neither.

## Limits

- **One radio, one channel**: the Pi moves its own WiFi to 2.4 GHz and ties
  itself to that router radio. No 2.4 GHz on the network, no hotspot.
- The travel hotspot stands aside while the setup hotspot runs.
- Its clients reach DHCP, mDNS and 8081 only.
- **Plan B protects the display's link, not the Pi**: on a network the
  family does not have to itself (holiday park, hotel), 8081, the token
  upload and the hotspot password are open to everyone on it. Private
  networks only; see [public-site.md](public-site.md).
- `STAY_HOME=1` leaves all of it out.

Details: the [firmware README](../firmware/minimed-coreink/README.md)
("Several WiFi networks, and plan B") and the
[appliance README](../appliance/README.md) (setup hotspot, WiFi watchdog,
travel hotspot).
