
def open_cash_revision(p, id):
    r=p.locator('[data-cash-edit-row="'+id+'"]')
    r.wait_for(state='attached')
    # Ordinary rows now live in the unified editor with a nested advance editor.
    if r.locator('xpath=ancestor::details[@id="manualOrdinaryDetails"]').count():
        outer=p.locator('#manualOrdinaryDetails')
        if not outer.evaluate('e=>e.open'):outer.locator(':scope > summary').click()
        if not r.evaluate('e=>e.open'):r.locator(':scope > summary').click()
    else:
        outer=p.locator('#cashCorrectionDetails')
        if not outer.evaluate('e=>e.open'):outer.locator(':scope > summary').click()
    nested=r.locator('[data-revision]')
    if not nested.evaluate('e=>e.open'):nested.locator(':scope > summary').click()
    return r
