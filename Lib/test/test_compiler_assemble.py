import dis
import io
import textwrap
import types

from test.support.bytecode_helper import AssemblerTestCase


# Tests for the code-object creation stage of the compiler.

class IsolatedAssembleTests(AssemblerTestCase):

    def complete_metadata(self, metadata, filename="myfile.py"):
        if metadata is None:
            metadata = {}
        for key in ['name', 'qualname']:
            metadata.setdefault(key, key)
        for key in ['consts']:
            metadata.setdefault(key, [])
        for key in ['names', 'varnames', 'cellvars', 'freevars']:
            metadata.setdefault(key, {})
        metadata.setdefault('fasthidden', None)
        for key in ['argcount', 'posonlyargcount', 'kwonlyargcount']:
            metadata.setdefault(key, 0)
        metadata.setdefault('firstlineno', 1)
        metadata.setdefault('filename', filename)
        return metadata

    def insts_to_code_object(self, insts, metadata):
        metadata = self.complete_metadata(metadata)
        seq = self.seq_from_insts(insts)
        return self.get_code_object(metadata['filename'], seq, metadata)

    def assemble_test(self, insts, metadata, expected):
        co = self.insts_to_code_object(insts, metadata)
        self.assertIsInstance(co, types.CodeType)

        expected_metadata = {}
        for key, value in metadata.items():
            if key == "fasthidden":
                # not exposed on code object
                continue
            if isinstance(value, list):
                expected_metadata[key] = tuple(value)
            elif isinstance(value, dict):
                expected_metadata[key] = tuple(value.keys())
            else:
                expected_metadata[key] = value

        for key, value in expected_metadata.items():
            self.assertEqual(getattr(co, "co_" + key), value)

        f = types.FunctionType(co, {})
        for args, res in expected.items():
            self.assertEqual(f(*args), res)

    def test_simple_expr(self):
        metadata = {
            'filename' : 'avg.py',
            'name'     : 'avg',
            'qualname' : 'stats.avg',
            'consts'   : {2 : 0},
            'argcount' : 2,
            'varnames' : {'x' : 0, 'y' : 1},
        }

        # code for "return (x+y)/2"
        insts = [
            ('RESUME', 0),
            ('LOAD_FAST', 0, 1),   # 'x'
            ('LOAD_FAST', 1, 1),   # 'y'
            ('BINARY_OP', 0, 1),   # '+'
            ('LOAD_CONST', 0, 1),  # 2
            ('BINARY_OP', 11, 1),   # '/'
            ('RETURN_VALUE', None, 1),
        ]
        expected = {(3, 4) : 3.5, (-100, 200) : 50, (10, 18) : 14}
        self.assemble_test(insts, metadata, expected)

    def test_call_intrinsic_n(self):
        from _testinternalcapi import run_with_test_intrinsic

        # Each tuple gives the slot, input count, output count and encoded operand.
        cases = [
            (31, 0, 1, 0xf9),
            (31, 2, 0, 0xfc),
            (31, 3, 1, 0xff),
            (32, 0, 0, 0x100),
            (31, 4, 1, 0x10f9),
            (31, 1, 2, 0x8fa),
            (31, 0, 2, 0x8f8),
            (255, 1, 3, 0xffb),
            (255, 256, 3, 0x40ff9),
        ]
        for slot, nargs, nresults, operand in cases:
            with self.subTest(slot=slot, nargs=nargs, nresults=nresults):
                effect = dis.stack_effect(dis.opmap['CALL_INTRINSIC_N'], operand)
                self.assertEqual(effect, nresults - nargs)
                insts = [
                    ('RESUME', 0),
                    *(('LOAD_SMALL_INT', i) for i in range(nargs)),
                    ('CALL_INTRINSIC_N', operand),
                    ('BUILD_TUPLE', nresults) if nresults else ('LOAD_CONST', 0),
                    ('RETURN_VALUE', None),
                ]
                co = self.insts_to_code_object(insts, {'consts': {None: 0}})
                instruction, = (i for i in dis.get_instructions(co)
                                if i.opname == 'CALL_INTRINSIC_N')
                self.assertEqual(instruction.arg, operand)
                prefixes = (instruction.offset - instruction.start_offset) // 2
                self.assertEqual(prefixes, (operand.bit_length() - 1) // 8)
                self.assertEqual(instruction.argrepr,
                                 f'intrinsic {slot}, {nargs} in, {nresults} out')
                func = types.FunctionType(co, {})
                if nresults > nargs + 1:
                    with self.assertRaisesRegex(ValueError, 'too few test arguments'):
                        run_with_test_intrinsic(slot, func)
                else:
                    expected = (nargs, *range(nargs))[:nresults] if nresults else None
                    self.assertEqual(run_with_test_intrinsic(slot, func), expected)
                with self.assertRaisesRegex(SystemError, f'unassigned intrinsic slot {slot}'):
                    func()

    def test_call_intrinsic_n_slot_in_use(self):
        from _testinternalcapi import run_with_test_intrinsic

        slot = 30

        def register_again():
            run_with_test_intrinsic(slot, self.fail)

        with self.assertRaisesRegex(RuntimeError, 'test intrinsic slot is in use'):
            run_with_test_intrinsic(slot, register_again)
        self.assertIsNone(run_with_test_intrinsic(slot, lambda: None))


    def test_expression_with_pseudo_instruction_load_closure(self):

        def mod_two(x):
            def inner():
                return x
            return inner() % 2

        inner_code = mod_two.__code__.co_consts[0]
        assert isinstance(inner_code, types.CodeType)

        metadata = {
            'filename' : 'mod_two.py',
            'name'     : 'mod_two',
            'qualname' : 'nested.mod_two',
            'cellvars' : {'x' : 0},
            'consts': {None: 0, inner_code: 1, 2: 2},
            'argcount' : 1,
            'varnames' : {'x' : 0},
        }

        instructions = [
            ('RESUME', 0,),
            ('LOAD_CLOSURE', 0, 1),
            ('BUILD_TUPLE', 1, 1),
            ('LOAD_CONST', 1, 1),
            ('MAKE_FUNCTION', None, 2),
            ('SET_FUNCTION_ATTRIBUTE', 8, 2),
            ('PUSH_NULL', None, 1),
            ('CALL', 0, 2),                     # (lambda: x)()
            ('LOAD_CONST', 2, 2),               # 2
            ('BINARY_OP', 6, 2),                # %
            ('RETURN_VALUE', None, 2)
        ]

        expected = {(0,): 0, (1,): 1, (2,): 0, (120,): 0, (121,): 1}
        self.assemble_test(instructions, metadata, expected)


    def test_exception_table(self):
        metadata = {
            'filename' : 'exc.py',
            'name'     : 'exc',
            'consts'   : {2 : 0},
        }

        # code for "try: pass\n except: pass"
        insts = [
            ('RESUME', 0),
            ('SETUP_FINALLY', 4),
            ('LOAD_CONST', 0),
            ('RETURN_VALUE', None),
            ('SETUP_CLEANUP', 10),
            ('PUSH_EXC_INFO', None),
            ('POP_TOP', None),
            ('POP_EXCEPT', None),
            ('LOAD_CONST', 0),
            ('RETURN_VALUE', None),
            ('COPY', 3),
            ('POP_EXCEPT', None),
            ('RERAISE', 1),
        ]
        co = self.insts_to_code_object(insts, metadata)
        output = io.StringIO()
        dis.dis(co, file=output)
        exc_table = textwrap.dedent("""
                                       ExceptionTable:
                                         L1 to L2 -> L2 [0]
                                         L2 to L3 -> L3 [1] lasti
                                    """)
        self.assertEndsWith(output.getvalue(), exc_table)
