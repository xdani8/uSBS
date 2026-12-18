/* HAL-Fuzz redirects this call to stdio.printf on the host.
   The stub produces no output when run without the harness. */
int iprintf(const char *fmt, ...)
{
    (void)fmt;
    return 0;
}
