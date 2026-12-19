; Read native segment endpoints and via layer spans. All dimensions in mil.
procedure(paramKey(o seg)
  if(seg then
    sprintf(nil "%s,%s,%s,%.6f,%.6f,%.6f,%.6f,%.6f,,,"
      o->net->name o->layer seg->objType
      xCoord(car(seg->startEnd)) yCoord(car(seg->startEnd))
      xCoord(cadr(seg->startEnd)) yCoord(cadr(seg->startEnd)) seg->width)
  else
    sprintf(nil "%s,,via,%.6f,%.6f,,,%.6f,%s,%s,%s"
      o->net->name xCoord(o->xy) yCoord(o->xy) o->definition->drillDiameter
      o->name car(o->startEnd) cadr(o->startEnd))
  )
)
procedure(paramObjects()
  let((items)
    unless(car(axlDBGetDesignUnits())=="mils" error("Expected mils"))
    foreach(o simFind("CLINES")
      foreach(seg o->segments items=cons(list(paramKey(o seg) seg) items))
    )
    foreach(o simFind("VIAS") items=cons(list(paramKey(o nil) o) items))
    items
  )
)
procedure(paramRead()
  let((fp)
    fp=outfile("objects.csv")
    fprintf(fp "net,layer,kind,x1,y1,x2,y2,size_mil,padstack,start,end\n")
    foreach(item paramObjects() fprintf(fp "%s\n" car(item)))
    close(fp)
  )
)

procedure(paramApply(edits)
  let((items hits obj pad)
    foreach(rule edits
      items=paramObjects()
      hits=setof(item items car(item)==car(rule))
      unless(length(hits)==1 error("Ambiguous or missing native object"))
      obj=cadar(hits)
      if(caddr(rule) then
        pad=axlDBCopyPadstack(obj->name obj->startEnd)
        unless(pad && axlPadstackEdit(pad 'drillDiameter cadr(rule))
          error("Cannot edit drill"))
        unless(length(axlReplacePadstack(list(obj) pad))==1 error("Cannot replace padstack"))
      else
        unless(axlChangeWidth(list(obj) cadr(rule) t) error("Cannot change width"))
      )
    )
    unless(axlShapeDynamicUpdate(nil t)==0 error("Dynamic copper update failed"))
    foreach(o simFind("CLINES")
      when(o->net->name=="GND" error("Unexpected GND on signal path"))
    )
    unless(axlSaveDesign(?design "variant.brd" ?noConfirm t ?noMru t) error("Save failed"))
  )
)
