from datetime import date, datetime, timezone
from io import BytesIO
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from xlsxwriter import Workbook

from app.database import get_db
from app.dependencies import grant, require_developer
from app.models import AccountLink, Farm, FarmMembership, PricingInquiry, User

router = APIRouter(prefix="/developer/reports", include_in_schema=False)
MISSING = "Not recorded"


def report_rows(db, kind):
    if kind == "enquiries":
        for r in db.scalars(select(PricingInquiry).order_by(PricingInquiry.id.desc())):
            message = r.message or ""
            crop = message.splitlines()[0][8:] if message.startswith("Crops · ") else None
            yield dict(ID=r.id, Name=r.full_name, Email=r.email, Mobile=r.contact_phone,
                       Area=f"{r.area} {r.area_unit}" if r.area else f"{r.acres_hundredths / 100:g} acres",
                       Subscription=r.plan, Crop=crop, Date=r.created_at, Message=message)
    else:
        crops = {}
        for uid, crop in db.execute(select(FarmMembership.user_id, Farm.crop).join(Farm).where(Farm.crop.is_not(None))):
            crops.setdefault(uid, set()).add(crop)
        users = select(User).outerjoin(AccountLink).where(
            or_(AccountLink.pending.is_(None), AccountLink.pending.is_(False)),
            or_(AccountLink.verified_at.is_not(None), User.external_id.is_not(None), User.role.in_(("admin","developer"))))
        for u in db.scalars(users.order_by(User.id.desc())):
            yield dict(ID=u.id, Name=u.full_name, Email=u.email, Mobile=u.contact_phone or u.phone,
                       Subscription=u.subscription_plan, Crop=", ".join(sorted(crops.get(u.id, ()))),
                       Date=u.created_at, Access=u.role)


@router.get("/{kind}")
def report(kind: Literal["enquiries","users"], name: str = "", area: str = "", subscription: str = "",
           crop: str = "", day: date | None = None, page: int = Query(1, ge=1), export: bool = False,
           actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    if kind == "enquiries":
        grant(actor, "inquiries")
    filters = {"Name":name, "Area":area, "Subscription":subscription, "Crop":crop}
    title = "Pricing enquiries" if kind == "enquiries" else "Registered users"
    when = "Date enquired (UTC)" if kind == "enquiries" else "Registration date (UTC)"
    rows = []
    count = 0
    for row in report_rows(db, kind):
        if day and row["Date"].date() != day:
            continue
        if any(value.strip().casefold() not in str(row.get(key) or MISSING).casefold() for key,value in filters.items()):
            continue
        if export or (page-1)*25 <= count < page*25:
            row[when] = row.pop("Date").strftime("%Y-%m-%d %H:%M:%S")
            rows.append({k:v if v not in ("",None) else MISSING for k,v in row.items()})
        count += 1
    if not export:
        return {"rows":rows,"total":count}
    stamp = datetime.now(timezone.utc)
    output = BytesIO()
    with Workbook(output, {"in_memory":True,"strings_to_formulas":False,"strings_to_urls":False}) as book:
        data = book.add_worksheet(title)
        keys = list(rows[0]) if rows else (["ID","Name","Email","Mobile","Area","Subscription","Crop","Message",when]
                                            if kind == "enquiries" else ["ID","Name","Email","Mobile","Subscription","Crop","Access",when])
        data.write_row(0,0,keys)
        for i,row in enumerate(rows,1):
            data.write_row(i,0,[row[key] for key in keys])
        data.freeze_panes(1,0)
        data.set_column(0,len(keys)-1,22)
        info = book.add_worksheet("Export details")
        for i,(key,value) in enumerate({"Report":title,"Exported":stamp.isoformat(),"Time zone":"UTC",
                                        **filters,when:day.isoformat() if day else ""}.items()):
            info.write_row(i,0,[key,value or "All"])
        info.set_column(0,1,32)
    filename = f"{title.replace(' ', '-')}_{stamp:%Y%m%dT%H%M%SZ}.xlsx"
    return Response(output.getvalue(),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition":f'attachment; filename="{filename}"'})
