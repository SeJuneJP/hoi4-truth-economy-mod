"""Create an isolated, instrumented settlement probe. Never ship this package."""
import argparse
from pathlib import Path
from runtime_package import ROOT, package


def prepare(output, mode):
    package(ROOT, output)
    runtime = output / 'Africa colonize'
    effects = runtime / 'common/scripted_effects/afc_antarctica_effects.txt'
    text = effects.read_text(encoding='utf-8')
    operation = {
        'baseline': 'transfer_state = PREV',
        'owner-first': 'set_state_owner = PREV\n        log = "AFC_PROBE owner assigned"\n        set_state_controller = PREV',
        'controller-first': 'set_state_controller = PREV\n        log = "AFC_PROBE controller assigned"\n        set_state_owner = PREV',
        'no-sync': 'transfer_state = PREV',
    }[mode]
    text = text.replace('transfer_state = PREV', 'log = "AFC_PROBE before transfer"\n        ' + operation + '\n        log = "AFC_PROBE after transfer"')
    if mode == 'no-sync':
        text = text.replace('    set_state_flag = afc_antarctica_colonized\n', '')
        text = text.replace('    cancel_resistance = yes\n    afc_antarctica_clear_reservation', '    set_state_flag = afc_antarctica_colonized\n    cancel_resistance = yes\n    afc_antarctica_clear_reservation')
    effects.write_text(text, encoding='utf-8')
    (runtime / 'common/on_actions/zz_afc_settlement_probe.txt').write_text('''on_actions = {
    on_startup = {
        effect = {
            log = "AFC_PROBE begin"
            1085 = {
                set_variable = { afc_antarctica_claimant = ENG }
                afc_antarctica_settle = yes
                if = {
                    limit = { is_owned_by = ENG is_controlled_by = ENG }
                    log = "AFC_PROBE PASS owned and controlled by ENG"
                }
            }
            log = "AFC_PROBE end"
        }
    }
}
''', encoding='utf-8')
    print(runtime)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mode', choices=('baseline', 'owner-first', 'controller-first', 'no-sync'), required=True)
    args = parser.parse_args()
    prepare(args.output, args.mode)
