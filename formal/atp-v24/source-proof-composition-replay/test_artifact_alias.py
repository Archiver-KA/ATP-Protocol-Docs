"""Read-only artifact-classification controls; no compiler/EVM/solver invocation."""
import copy
import json
from pathlib import Path
import types
import unittest

HERE = Path(__file__).resolve().parent
OUT = HERE / 'runs/20260920T140932844062Z/workspace/out'


def load_validator():
    module = types.ModuleType('captured_artifact_validator')
    module.__file__ = str(HERE / 'run_replay.py')
    exec(compile((HERE / 'run_replay.py').read_bytes(), module.__file__, 'exec'), module.__dict__)
    return module


class SourceOnlyAliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = load_validator()
        cls.alias = json.loads((OUT / 'console2.sol/console2.json').read_bytes())
        cls.output = json.loads(next((OUT / 'build-info').glob('*.json')).read_bytes())['output']

    def accept(self, artifact, output=None):
        return self.validator.classify_source_only_alias(artifact, 'console2.sol/console2.json', [output or self.output])

    def test_actual_bound_alias_accepted_without_counting_as_contract(self):
        row = self.accept(self.alias)
        self.assertTrue(row['notACompiledContract'])
        self.assertEqual((row['sourceId'], row['importedName'], row['alias']), (18, 'console', 'console2'))

    def test_any_nonempty_abi_bytecode_or_link_map_rejected(self):
        for field, value in [('abi', [{'type': 'function', 'name': 'x'}]),
                             ('bytecode', {'object': '0x01', 'linkReferences': {}}),
                             ('deployedBytecode', {'object': '0x01', 'linkReferences': {}}),
                             ('bytecode', {'object': '0x', 'linkReferences': {'x': {}}})]:
            artifact = copy.deepcopy(self.alias)
            artifact[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.accept(artifact)

    def test_extra_metadata_or_unknown_fields_rejected(self):
        for name in ['rawMetadata', 'metadata', 'extra']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.accept({**self.alias, name: ''})

    def test_source_id_ast_or_artifact_name_mismatch_rejected(self):
        bad = copy.deepcopy(self.alias)
        bad['id'] = 17
        with self.assertRaises(ValueError):
            self.accept(bad)
        bad = copy.deepcopy(self.alias)
        bad['ast']['id'] += 1
        with self.assertRaises(ValueError):
            self.accept(bad)
        with self.assertRaises(ValueError):
            self.validator.classify_source_only_alias(self.alias, 'console2.sol/another.json', [self.output])

    def mutate_bound_ast(self, mutate):
        artifact, output = copy.deepcopy(self.alias), copy.deepcopy(self.output)
        mutate(artifact['ast'])
        output['sources']['lib/forge-std/src/console2.sol']['ast'] = artifact['ast']
        return artifact, output

    def test_contract_declaration_cannot_masquerade_as_import_only_source(self):
        artifact, output = self.mutate_bound_ast(lambda ast: ast['nodes'].append({'nodeType': 'ContractDefinition', 'name': 'Hidden'}))
        with self.assertRaises(ValueError):
            self.accept(artifact, output)

    def test_alias_export_reference_and_import_source_unit_are_verified(self):
        mutations = [lambda ast: ast['exportedSymbols'].update(console2=[999]),
                     lambda ast: ast['nodes'][1].update(sourceUnit=999),
                     lambda ast: ast['nodes'][1]['symbolAliases'][0]['foreign'].update(referencedDeclaration=999)]
        for mutate in mutations:
            artifact, output = self.mutate_bound_ast(mutate)
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                self.accept(artifact, output)

    def test_foreign_declaration_must_be_exported_and_compiled(self):
        for key in ['export', 'contract']:
            output = copy.deepcopy(self.output)
            if key == 'export':
                output['sources']['lib/forge-std/src/console.sol']['ast']['exportedSymbols']['console'] = [999]
            else:
                del output['contracts']['lib/forge-std/src/console.sol']['console']
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.accept(self.alias, output)

    def test_source_with_own_compiled_contract_is_rejected(self):
        output = copy.deepcopy(self.output)
        output['contracts']['lib/forge-std/src/console2.sol'] = {'Hidden': {}}
        with self.assertRaises(ValueError):
            self.accept(self.alias, output)

    def test_real_contract_missing_metadata_is_rejected_even_if_emptied(self):
        real = json.loads((OUT / 'EscrowVault.sol/EscrowVault.json').read_bytes())
        real.pop('rawMetadata')
        for artifact in [real, {key: value for key, value in real.items() if key in {'abi', 'bytecode', 'deployedBytecode', 'ast', 'id'}}]:
            for emptied in [False, True]:
                candidate = copy.deepcopy(artifact)
                if emptied:
                    candidate['abi'] = []
                    candidate['bytecode'] = candidate['deployedBytecode'] = {'object': '0x', 'linkReferences': {}}
                with self.subTest(emptied=emptied), self.assertRaises(ValueError):
                    self.validator.classify_source_only_alias(candidate, 'EscrowVault.sol/EscrowVault.json', [self.output])


if __name__ == '__main__':
    unittest.main()
