from datetime import date, datetime, timezone
from io import BytesIO
from typing import Literal

from fastapi import HTTPException, APIRouter, Depends, Query, Response
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session
from xlsxwriter import Workbook

from app.database import get_db
from app.audit import record_audit
from app.controls import writable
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
                       Area=f"{r.area} {r.area_unit}" if r.area else (f"{r.acres_hundredths / 100:g} acres" if r.acres_hundredths else None),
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
           crop: str = "", day: date | None = None, page: int = Query(1, ge=1), size: int = 10, export: bool = False,
           actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    if size not in (10,20,40):
        raise HTTPException(422,"Choose 10, 20 or 40 rows.")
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
        if export or (page-1)*size <= count < page*size:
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

@router.post("/{kind}/{record_id}/delete", dependencies=[Depends(writable)])
def delete_record(kind: Literal["users","enquiries"], record_id: int,
                  actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    if kind == "enquiries":
        grant(actor,"inquiries")
        model = PricingInquiry
    else:
        model = User
        if record_id == actor.id:
            raise HTTPException(409,"You cannot delete your signed-in developer account.")
        # Serialize developer removal, including concurrent requests by different developers.
        developers = list(db.scalars(select(User).where(User.role=="developer").order_by(User.id).with_for_update()))
        if not any(u.id == actor.id and u.is_active for u in developers):
            raise HTTPException(403,"Developer access required.")
        if any(u.id == record_id for u in developers) and not any(
                u.id != record_id and u.is_active and u.developer_grants in range(4) for u in developers):
            raise HTTPException(409,"Keep at least one active developer.")
    removed = db.execute(delete(model).where(model.id==record_id))
    if not removed.rowcount:
        raise HTTPException(404,"Record unavailable.")
    record_audit(db,actor,"report.record.deleted",kind,record_id)
    db.commit()
    return {"deleted":True}
