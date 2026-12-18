/* arch/cc.h */
#include <stdint.h>
typedef uint8_t u8_t; typedef int8_t s8_t;
typedef uint16_t u16_t; typedef int16_t s16_t;
typedef uint32_t u32_t; typedef int32_t s32_t;
typedef uintptr_t mem_ptr_t;
#define U16_F "u"
#define S16_F "d"
#define X16_F "x"
#define U32_F "u"
#define S32_F "d"
#define X32_F "x"
#define PACK_STRUCT_FIELD(x) x
#define PACK_STRUCT_STRUCT
#define PACK_STRUCT_BEGIN
#define PACK_STRUCT_END
#define LWIP_UNUSED_ARG(x) (void)(x)
#define LWIP_PLATFORM_ASSERT(x) do { } while (0)
#define LWIP_PLATFORM_DIAG(x)   do { } while (0)
#define LITTLE_ENDIAN 1234
#define BIG_ENDIAN 4321
#define BYTE_ORDER LITTLE_ENDIAN
