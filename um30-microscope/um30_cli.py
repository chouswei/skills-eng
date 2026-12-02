#!/usr/bin/env python3
"""
CLI for UM30-GN08 microscope control.

Usage:
    um30_cli.py info
    um30_cli.py led get
    um30_cli.py led set <level>
    um30_cli.py led on|off
    um30_cli.py focus get
    um30_cli.py focus set <steps>
    um30_cli.py focus area <0-25|all|local>
    um30_cli.py focus single|continuous|manual|stop
    um30_cli.py remote on|off
"""

import sys
import argparse
from um30 import UM30, UM30Error


LENS_NAMES = {
    UM30.LENS_4X: '4X',
    UM30.LENS_10X: '10X',
    UM30.LENS_FL: 'FL',
    UM30.LENS_FLC: 'FLC',
    UM30.LENS_TL: 'TL'
}


def cmd_info(um: UM30):
    """Show device info."""
    try:
        sn = um.serial_number()
        lens = um.lens_type()
        mag = um.magnification()
        route = um.total_route()
        status = um.status()

        print(f"Serial Number: {sn}")
        print(f"Lens Type: {LENS_NAMES.get(lens, f'Unknown ({lens})')}")
        print(f"Magnification: {mag}")
        print(f"Total Route: {route} steps")
        print(f"Status:")
        print(f"  Remote Control: {'Enabled' if status['remote_control'] else 'Disabled'}")
        print(f"  Autofocus: {'Active' if status['autofocus_active'] else 'Inactive'}")
        print(f"  LED: {'Off' if status['led_off'] else 'On'}")
        print(f"  Motor: {'Initialized' if status['motor_init'] else 'Not initialized'}")
    except UM30Error as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def cmd_led(um: UM30, subcmd: str, value: str = None):
    """LED control."""
    try:
        if subcmd == 'get':
            level = um.led_level()
            max_level = um.led_max()
            print(f"LED Level: {level} / {max_level}")
        elif subcmd == 'set':
            if value is None:
                print("Error: 'led set' requires a level", file=sys.stderr)
                return 1
            level = int(value)
            um.set_led(level)
            print(f"LED set to {level}")
        elif subcmd == 'on' or subcmd == 'off':
            um.led_on_off()
            print(f"LED toggled")
        else:
            print(f"Error: Unknown led subcommand '{subcmd}'", file=sys.stderr)
            return 1
    except UM30Error as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Error: Invalid value '{value}'", file=sys.stderr)
        return 1
    return 0


def cmd_focus(um: UM30, subcmd: str, value: str = None):
    """Focus control."""
    try:
        if subcmd == 'get':
            pos = um.focus_position()
            print(f"Focus Position: {pos} steps")
        elif subcmd == 'set':
            if value is None:
                print("Error: 'focus set' requires steps", file=sys.stderr)
                return 1
            steps = int(value)
            um.set_focus_position(steps)
            print(f"Focus position set to {steps}")
        elif subcmd == 'area':
            if value is None:
                print("Error: 'focus area' requires area number, 'all', or 'local'", file=sys.stderr)
                return 1
            if value == 'all':
                area = UM30.AREA_ALL
            elif value == 'local':
                area = UM30.AREA_LOCAL
            else:
                area = int(value)
            um.set_focus_area(area)
            print(f"Focus area set to {value}")
        elif subcmd == 'single':
            um.autofocus_single()
            print("Single autofocus started")
        elif subcmd == 'continuous':
            um.autofocus_continuous()
            print("Continuous autofocus started")
        elif subcmd == 'manual':
            um.autofocus_manual()
            print("Manual focus mode")
        elif subcmd == 'stop':
            um.autofocus_stop()
            print("Autofocus stopped")
        else:
            print(f"Error: Unknown focus subcommand '{subcmd}'", file=sys.stderr)
            return 1
    except UM30Error as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Error: Invalid value '{value}'", file=sys.stderr)
        return 1
    return 0


def cmd_remote(um: UM30, subcmd: str):
    """Remote control enable/disable."""
    try:
        if subcmd == 'on':
            um.remote_enable()
            print("Remote control enabled")
        elif subcmd == 'off':
            um.remote_disable()
            print("Remote control disabled")
        else:
            print(f"Error: Unknown remote subcommand '{subcmd}'", file=sys.stderr)
            return 1
    except UM30Error as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(
        description='UM30-GN08 microscope CLI',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--port', default='/dev/ttyUSB0', help='Serial port (default: /dev/ttyUSB0)')
    parser.add_argument('command', help='Command: info, led, focus, remote')
    parser.add_argument('subcommand', nargs='?', help='Subcommand')
    parser.add_argument('value', nargs='?', help='Value for subcommand')

    args = parser.parse_args()

    try:
        with UM30(port=args.port) as um:
            if args.command == 'info':
                return cmd_info(um)
            elif args.command == 'led':
                return cmd_led(um, args.subcommand, args.value)
            elif args.command == 'focus':
                return cmd_focus(um, args.subcommand, args.value)
            elif args.command == 'remote':
                return cmd_remote(um, args.subcommand)
            else:
                print(f"Error: Unknown command '{args.command}'", file=sys.stderr)
                parser.print_help()
                return 1
    except ImportError as e:
        print(f"Error: {e}", file=sys.stderr)
        print("Install dependencies: pip install -r requirements.txt", file=sys.stderr)
        return 1
    except FileNotFoundError:
        print(f"Error: Serial port {args.port} not found", file=sys.stderr)
        return 1
    except PermissionError:
        print(f"Error: Permission denied on {args.port}", file=sys.stderr)
        print("Add user to 'dialout' group: sudo usermod -aG dialout $USER", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
