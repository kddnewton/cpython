#ifndef Py_INTERNAL_INTRINSIC_H
#define Py_INTERNAL_INTRINSIC_H
#ifdef __cplusplus
extern "C" {
#endif

#ifndef Py_BUILD_CORE
#  error "this header requires Py_BUILD_CORE define"
#endif

#include "pycore_structs.h"       // _PyStackRef

// CALL_INTRINSIC_N passes borrowed stack references in source order.
// The results array is uninitialized. On success, fill all nresults slots with
// new references (bottom of stack first) and return 0. On error, release any
// partial results and return -1 with an exception set.
typedef int (*intrinsic_func_n)(PyThreadState *, const _PyStackRef *args,
                                int nargs, PyObject **results, int nresults);

#define INTRINSIC_N_SLOTS 256
#define INTRINSIC_N_MAX_OUTPUTS 3

// The low byte holds five slot bits, two input-count bits and one output bit.
// Bits 8-10 extend the slot, bit 11 extends the output count, and bits 12
// and above extend the input count.
#define INTRINSIC_N_OPARG(slot, nargs, nresults) \
    ((((nargs) >> 2) << 12) | (((nresults) >> 1) << 11) | \
     ((slot) << 3) | (((nargs) & 3) << 1) | ((nresults) & 1))
#define INTRINSIC_N_SLOT(oparg) (((oparg) >> 3) & 255)
#define INTRINSIC_N_NARGS(oparg) ((((oparg) >> 12) << 2) | (((oparg) >> 1) & 3))
#define INTRINSIC_N_NRESULTS(oparg) ((((oparg) >> 10) & 2) | ((oparg) & 1))

enum {
    // Add CPython's N-ary intrinsics before the first extension slot.
    INTRINSIC_TYPEALIAS,
    INTRINSIC_IMPORT_STAR,
    INTRINSIC_ADD_CONDITIONAL_ANNOTATION,
    INTRINSIC_N_FIRST_EXTENSION
};

extern int _PyIntrinsics_ImportStar(PyThreadState *, const _PyStackRef *, int,
                                    PyObject **, int);
extern int _PyIntrinsics_AddConditionalAnnotation(
    PyThreadState *, const _PyStackRef *, int, PyObject **, int);

/* Unary Functions: */
#define INTRINSIC_1_INVALID                      0
#define INTRINSIC_PRINT                          1
#define INTRINSIC_FREEZE_SET                     2
#define INTRINSIC_STOPITERATION_ERROR            3
#define INTRINSIC_ASYNC_GEN_WRAP                 4
#define INTRINSIC_UNARY_POSITIVE                 5
#define INTRINSIC_LIST_TO_TUPLE                  6
#define INTRINSIC_TYPEVAR                        7
#define INTRINSIC_PARAMSPEC                      8
#define INTRINSIC_TYPEVARTUPLE                   9
#define INTRINSIC_SUBSCRIPT_GENERIC             10

#define MAX_INTRINSIC_1                         10


/* Binary Functions: */
#define INTRINSIC_2_INVALID                      0
#define INTRINSIC_PREP_RERAISE_STAR              1
#define INTRINSIC_TYPEVAR_WITH_BOUND             2
#define INTRINSIC_TYPEVAR_WITH_CONSTRAINTS       3
#define INTRINSIC_SET_FUNCTION_TYPE_PARAMS       4
#define INTRINSIC_SET_TYPEPARAM_DEFAULT          5
#define INTRINSIC_MATCH_CLASS_ISINSTANCE         6

#define MAX_INTRINSIC_2                          6

typedef PyObject *(*intrinsic_func1)(PyThreadState* tstate, PyObject *value);
typedef PyObject *(*intrinsic_func2)(PyThreadState* tstate, PyObject *value1, PyObject *value2);

typedef struct {
    intrinsic_func1 func;
    const char *name;
} intrinsic_func1_info;

typedef struct {
    intrinsic_func2 func;
    const char *name;
} intrinsic_func2_info;

PyAPI_DATA(const intrinsic_func1_info) _PyIntrinsics_UnaryFunctions[];
PyAPI_DATA(const intrinsic_func2_info) _PyIntrinsics_BinaryFunctions[];

#ifdef __cplusplus
}
#endif
#endif  // !Py_INTERNAL_INTRINSIC_H
