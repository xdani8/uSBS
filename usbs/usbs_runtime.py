from usbs_assembler import asm


# ASan shadow tags (byte values in shadow memory)
TAG_VALID = 0x00
TAG_REDZONE = 0xFA
TAG_FREED = 0xFD  # UAF: poison-on-free


class USBSRuntime(object):
	def __init__(self,context):
		self.context = context

	def _shadow_delta_imm(self):
		"""Immediate used by add.w for 1:1 shadow (addr + delta)."""
		return self.context.shadow_delta

	def get_lookup_code(self,base,mapping_off):
		lookup = '''
		lookup:
		push {r1,r2}
		mov r1,r0
		ldr r0, =%s
		ldr r2, =%s
		sub r1, r2
		add r1, r1
		add r1, r1
		add r1, r0
		movw r2, #%s
		movt r2, #%s
		add r1, r2
		ldr r1, [r1]
		add r0,r1
		adds r0,0x1
		pop {r1,r2}
		bx  lr
		'''
		# TODO: we should use adds r0,0x1 depending if we're manipulating addresses referring to thumb or normal
		# arm assembly. It is safe to assume it is always thumb in arm IoT but it's a todo. Probably it could
		# not be done at instrumentation 	# time, or we should setup two routines, one for thumb destinations
		# and one not.
		# Keep the lookup size independent of mapping_off. A pseudo-LDR may
		# become a MOV for the sizing placeholder and a literal-pool load
		# for the final offset, shifting all emitted code by four bytes.
		table_offset = (mapping_off - 4) & 0xffffffff
		return asm(lookup % (self.context.newbase, base,
			table_offset & 0xffff, table_offset >> 16), self.context.newbase)



	# * get_lookup_code breakdown:
	# save r1 and r2
	# put old target in r1
	# load newbase in r0
	# load old base in r2
	# r1 = r1 - r2 calculates the target offset from old base
	# r1 = 4 * r1 quaduplicates the offset
	# r1 = r1 + r0 adds the new base to the quadruplicated offset
	# loads in r2 the offset of the lookup table (= 0x1732)
	# adds the lookup table offset to r1 WHY?
	# loads the value pointed by r1 in r1
	# adds the value in r1 (probably the new offset) to r0 (the new base)
	# restores r2 and r1

	def get_malloc_wrapper(self, real_malloc_addr, vmabase):
		"""Heap malloc wrapper: redzones + clear user shadow (reuse after free)."""
		if not real_malloc_addr:
			return ""
		delta = self._shadow_delta_imm()
		# Block layout: [4B size meta][user size][4B back redzone]
		# Shadow: meta/back = TAG_REDZONE, user bytes = TAG_VALID
		code = '''
		push {{r4, r5, r6, r7, lr}}
		mov r4, r0
		adds r0, #8
		ldr r5, ={malloc}
		blx r5
		cmp r0, #0
		beq end_malloc
		str r4, [r0]
		add.w r5, r0, #{delta}
		ldr r6, =0x{rz:08X}
		str r6, [r5]
		adds r5, r0, #4
		add.w r5, r5, #{delta}
		mov r7, r4
		movs r6, #{valid}
		cmp r7, #0
		beq skip_zero
	zero_loop:
		strb r6, [r5]
		adds r5, #1
		subs r7, #1
		bne zero_loop
	skip_zero:
		adds r5, r0, #4
		add r5, r5, r4
		add.w r5, r5, #{delta}
		ldr r6, =0x{rz:08X}
		str r6, [r5]
		adds r0, #4
	end_malloc:
		pop {{r4, r5, r6, r7, pc}}
		'''.format(
			malloc=real_malloc_addr,
			delta=delta,
			rz=(TAG_REDZONE << 24) | (TAG_REDZONE << 16) | (TAG_REDZONE << 8) | TAG_REDZONE,
			valid=TAG_VALID,
		)
		return asm(code, vmabase)

	def get_free_wrapper(self, real_free_addr, vmabase):
		"""Poison-on-free UAF: mark whole block TAG_FREED in shadow, then real free."""
		if not real_free_addr:
			return ""
		delta = self._shadow_delta_imm()
		code = '''
		push {{r4, r5, r6, lr}}
		cmp r0, #0
		beq end_free
		subs r0, #4
		ldr r4, [r0]
		adds r4, #8
		add.w r5, r0, #{delta}
		movs r6, #{freed}
	poison_loop:
		strb r6, [r5]
		adds r5, #1
		subs r4, #1
		bne poison_loop
		ldr r5, ={free}
		blx r5
	end_free:
		pop {{r4, r5, r6, pc}}
		'''.format(
			free=real_free_addr,
			delta=delta,
			freed=TAG_FREED,
		)
		return asm(code, vmabase)
