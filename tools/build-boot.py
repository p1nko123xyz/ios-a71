#!/usr/bin/env python3
"""Build an A71 shim boot image from an XNU kernel, stamping the wall clock.

  build-boot.py --kernel KERNEL --out BOOT.img [--epoch UNIX] [--no-battery]

The boot-arg `sweetepoch` is read by patch 0086 (SweetPlatformExpert) and only
takes effect with that kernel or newer; older kernels ignore it. Reproduces the
known-good `shim-boot-a71-batt.img` byte-for-byte when called with the same
kernel, no epoch and the defaults.
"""
import argparse, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

BASE_CMDLINE = (
    "debug=0xc serial=3 cpus=6 keepsyms=1 -noprogress rd=ufsroot0 "
    "unentitled_ios_sim_launch=1 ignition_level=1 wdt_test=no_user_checkin "
    "ufsrw=1 rootrw=1 launchd_unsecure_cache=1 wdt=-1 sweetfb_hz=30 "
    "sweetusb=2 sweettouchbitbang=1%SBATTERY% sweetfb_noconsole=1 "
    "sweetsample=MobileGestaltHel,containermanager,amfid,lsd,SpringBoard,"
    "backboardd,Preferences,vmd "
    "sweetnull=MobileGestaltHel,launchd,backboardd,SpringBoard,lsd"
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epoch", type=int, default=None,
                    help="Unix time for sweetepoch (default: now)")
    ap.add_argument("--no-battery", action="store_true")
    ap.add_argument("--adt", default=os.path.join(ROOT, "shim", "out", "sweet-a71.adt"))
    ap.add_argument("--dtb", default=os.path.join(ROOT, "shim", "out", "a71-stock.dtb"))
    ap.add_argument("--shim", default=os.path.join(ROOT, "shim", "out", "Image"))
    args = ap.parse_args()

    cmdline = BASE_CMDLINE.replace(
        "%SBATTERY%", "" if args.no_battery else " sweetbattery=1")
    if args.epoch is not None:
        cmdline += " sweetepoch=%d" % args.epoch
    if len(cmdline) >= 608:
        sys.exit("cmdline too long for the payload header")

    payload = os.path.splitext(args.out)[0] + ".payload.bin"
    subprocess.run([sys.executable, os.path.join(HERE, "mkpayload.py"),
                    args.kernel, args.adt, payload, "--cmdline", cmdline],
                   check=True)
    subprocess.run([sys.executable, os.path.join(HERE, "mkbootv2.py"),
                    "--kernel", args.shim, "--ramdisk", payload,
                    "--dtb", args.dtb, "-o", args.out], check=True)

    # Verify the packed payload round-trips.
    chk = os.path.splitext(args.out)[0] + ".check"
    os.makedirs(chk, exist_ok=True)
    subprocess.run([sys.executable, os.path.join(HERE, "unpack_bootv2.py"),
                    args.out, chk], check=True, stdout=subprocess.DEVNULL)
    if open(os.path.join(chk, "ramdisk"), "rb").read() != open(payload, "rb").read():
        sys.exit("packed ramdisk does not match payload")
    print("ok: %s (payload md5 %s)" % (args.out, __import__("hashlib").md5(
        open(payload, "rb").read()).hexdigest()))


if __name__ == "__main__":
    main()
