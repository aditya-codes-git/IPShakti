from backend.config import Settings
from backend.generation import Generator
from backend.models import ProductFacts, Evidence
from backend.verification import verify
def main():
    s=Settings()
    e=Evidence(id='patents-3-p',title='Patents Act',locator='Section 3(p)',text='(p) an invention which in effect, is traditional knowledge or which is an aggregation or duplication of known properties of traditionally known component or components.',url='https://ipindia.gov.in/',jurisdiction='India',version='POC snapshot',checked_on='2026-12-03')
    g=Generator(s,provider='nvidia')
    try:
        answer=g.generate('What does Section 3(p) say about traditional knowledge?',ProductFacts(),'India',[e])
        claims,errors=verify(answer,[e])
        supported=bool(claims) and g.check_support(claims,[e])
        print({'provider':'nvidia','claims':len(claims),'quote_errors':errors,'support_passed':supported})
        print(answer.model_dump())
        assert supported
    except Exception as exc:
        import httpx
        print({'failure':type(exc).__name__,'http_status':exc.response.status_code if isinstance(exc,httpx.HTTPStatusError) else None})
        raise SystemExit(1)

if __name__ == '__main__':
    main()
