"""Offline test of an extracted CCO + QUDT download. No packaged Python is executed."""
import csv
import json
import sys
from decimal import localcontext
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

import rdflib as rdf
from rdflib import Graph, Namespace, OWL, RDF, URIRef, XSD

C = Namespace('https://www.commoncoreontologies.org/')
P = Namespace('urn:example:context:')
B = Namespace('urn:cco-qudt:rule:')
Q = Namespace('http://qudt.org/schema/qudt/')
U = Namespace('http://qudt.org/vocab/unit/')
K = Namespace('http://qudt.org/vocab/quantitykind/')
S = Namespace('urn:demo:')
# Only run the reviewed, offline queries from the ZIP.
QUERIES = {
    'recover-requests.rq': '5a84c0e9f5c81a9a98678ae5bb7fbc033ac35f2f0a2302808fe2b9d82f5767b6',
    'to-qudt.rq': '31272c3d5105a471d793967dfd92c442ba00c23961db80e5874340e3180f15ec',
    'convert.rq': 'a6b2e0eb473a061d8e3c16f9325ce50dfdcb7f399d242c0a0e14dfbcba7227a0',
    'recover.rq': 'cc2dc596307f551308edf534809fd7e8c23cc7ec9d95c417683313b4aec467e9',
    'salt-convert.rq': 'cdfb04b09309339f85bae21b6f56f3bf459cd8614a7402ac160ce9d6fb325e43',
    'derive.rq': '44d8b8f6c84383a85db866d433933e3eb3872e96a24124daee05a76dc8d398f0',
    'dimensions.rq': '47bc0fb746384700a4861df2cdf73d4a0f62445a68f4e05fc57c520465a8fa8e'
}


def check(test, reason):
    if not test:
        raise ValueError('QUDT bundle: ' + reason)


def verify(folder, g):
    """g is the three pinned publisher files, parsed by check_measure.py."""
    folder = Path(folder)
    root = folder/'mappings/QUDT'
    check(not (folder/'extracts').exists(), 'catalog is a separate selection')
    parts = {f.relative_to(folder).as_posix(): sha256(f.read_bytes()).hexdigest()
             for d in ('mappings', 'queries') for f in (folder/d).rglob('*') if f.is_file()}
    check(sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest() ==
          "0576a4bfabcae2ee18245ea966abf54e1621a30a722aae7ffd5afea9216d16b3", 'unexpected adapter data or query bytes')
    check(len(g) == 121933, 'expected the QUDT 3.5.5 vocabulary graph')

    def table(name):
        with (root/'units'/name).open(encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f))

    def run(name, data=g):
        raw = (folder/"queries"/name).read_bytes()
        check(sha256(raw).hexdigest() == QUERIES[name], 'unreviewed query ' + name)
        with localcontext() as ctx:
            ctx.prec = 75
            return data.query(raw.decode('utf-8'))

    def read(*names):
        data = Graph()
        for name in names:
            raw = (root/name).read_bytes()
            check(b'urn:example:local-unit:' not in raw, 'unresolved local identifier')
            data.parse(data=raw, format='turtle')
        check((None, OWL.imports, None) not in data, 'unexpected mapping import')
        return data

    # The mapping uses CCO identifiers without silently adding the catalog to the download.
    withheld = {C[f'ont{i:08}'] for i in (1502, 1557, 1462, 1664, 1636, 1495)}
    decisions = table('decisions.csv')
    groups = {}
    for row in decisions:
        groups.setdefault(row['decision'], set()).add(C[row['cco']])
    check(len(decisions) == len(set.union(*groups.values())) == 141 and groups['Hold'] == withheld,
          'unit inventory or withheld set')
    rules = read('units/rules.ttl')
    check(len(rules) == 147 * 6, 'unexpected rule statements')
    for file, names, count, size in [('rules.csv', ['Convert'], 147, 99),
            ('transfer-only.csv', ['Export only'], 21, 20),
            ('extensions.csv', ['Bridge', 'Conditional'], 20, 16)]:
        rows = table(file)
        ids = {C[r['cco']] for r in rows}
        check(len(rows) == count and len(ids) == size and ids == set.union(*(groups[n] for n in names)),
              'unit coverage ' + file)
        check(len({(r['cco'], r['kind'], r.get('scope') or r['convention']) for r in rows}) == count,
              'duplicate mapping in ' + file)
        for r in rows:
            kind, unit = K[r['kind']], U[r['unit']]
            dimension = g.value(unit, Q.hasDimensionVector, any=False)
            check(dimension and (kind, Q.hasDimensionVector, dimension) in g and
                  (kind, Q.applicableUnit, unit) in g, 'kind or dimension ' + r['cco'])
            if file == 'rules.csv':
                key = B[r['scope'] + '-' + r['cco']]
                pairs = [(B.unit, C[r['cco']]), (B.kind, kind), (B.qudt, unit),
                         (B.scope, P[r['scope']]), (B.vector, dimension)]
                check(all((key, pred, obj) in rules for pred, obj in pairs) and
                      Fraction(str(rules.value(key, B.factor, any=False))) == Fraction(r['factor']) ==
                      Fraction(str(g.value(unit, Q.conversionMultiplier, any=False))), 'rule ' + str(key))
    print('QUDT 3.5.5 | 188 routes for 135 catalog IDs, six withheld, no catalog imports')

    demo = Graph().parse(data=(folder/'mappings/example.ttl').read_bytes(), format='turtle')
    g += rules
    g += demo
    direct = list(run('convert.rq'))
    expected_direct = {
        'acReport':2500,'distanceReport':'0.9144','electricHorsepowerReport':746,
        'energyReport':1,'forceReport':'9.80665','freezingReport':0,'imperialGallonReport':'4.54609',
        'itCalorieReport':'4.1868','massReport':1000,'meanGregorianMonthReport':2629746,
        'meanJulianMonthReport':2629800,'metricHorsepowerReport':'735.49875','pressureReport':1,
        'repeatA':'0.280','saltAmountReport':1,'spacingA':'0.280','spacingNm':'2.80',
        'thCalorieReport':'4.184','timeReport':'1/60','usGallonReport':'3.785411784','workReport':10000000}
    got = {x.report: Fraction(str(x.dividend))/Fraction(str(x.divisor)) for x in direct}
    check(len(direct)==21 and got=={S[k]:Fraction(v) for k,v in expected_direct.items()},
          'prior demo conversion changed')
    check(set(demo.subjects(RDF.type, C.ont00002087))-set(got) == {S.grade,S.unclearReport},
          'wrong withheld reports')
    g -= demo
    print('QUDT | 21 prior results reproduced, ambiguous gallon and ordinal grade withheld')
    for batch, source, count in [('direct', read('units/valid-requests.ttl'),21),
            ('scoped', read('units/bridge-data.ttl','units/bridge-context.ttl'),20)]:
        trace = read('results/'+batch+'/links.ttl')
        view = read('results/'+batch+'/values.ttl')
        projected = run('to-qudt.rq', source + trace).graph
        check(set(projected) == set(view) and len(set(projected.subjects(RDF.type,Q.QuantityValue))) == count,
              'QUDT projection mismatch ' + batch)
        restored = run('recover.rq', projected + trace).graph
        supported = {t for t in source if t[1] in (C.ont00002088,C.ont00002089,C.ont00002090,RDF.type)}
        check(set(restored)==supported,'return path mismatch ' + batch)
        if batch=='direct':
            targets=read('results/direct/targets.ttl')
            check(len(targets)==21 and set(run('recover-requests.rq',view+trace+targets).graph)==set(source),
                  'conversion requests changed')
            print('QUDT | recovered all',len(source),'eligible request statements with target records')
        report = next(source.subjects(RDF.type, C.ont00002087))
        source.add((report,C.ont00002090,rdf.Literal('12345678.00', datatype=XSD.decimal)))
        projected = run('to-qudt.rq', source + trace).graph
        check(len(set(projected.subjects(RDF.type,Q.QuantityValue))) == count-1, 'conflicting source number')
        print('QUDT |',batch,count,'projected values,',len(restored),'supported CCO statements recovered')
    g += read('units/demo-data.ttl', 'units/demo-context.ttl')
    expected = table('demo.csv')
    hits = list(run('convert.rq'))
    check(len(hits) == len(expected) == len({x.report for x in hits}) == 20, 'conversion count')
    for hit in hits:
        target = next(r for r in expected if r['report'] == str(hit.report))
        check(all(str(hit[k]) == target[k] for k in target if k in hit.labels), 'wrong pairing')
        exact = Fraction(str(hit.dividend)) / Fraction(str(hit.divisor))
        check(exact == Fraction(int(target['exactNumerator']), int(target['exactDenominator'])) and
              abs(Fraction(str(hit.converted)) - exact) < Fraction(1, 10**16), 'conversion result')
    shared = [x for x in hits if x.result == S.sharedVolume]
    check(len(shared) == 2 and {x.source for x in shared} == {U.GAL_US, U.GAL_UK} and
          all(Fraction(str(x.converted)) == Fraction('17.20882265712456') for x in shared),
          'one result under two gallon conventions')
    g.remove((S.sharedUKReport, P.convention, None))
    g.add((S.sharedUSReport, P.convention, P.imperialLiquid))
    g.add((S.mass, P.scope, P.avoirdupoisMass))
    g.add((S.forceReport, C.ont00002090, rdf.Literal('2.0', datatype=XSD.decimal)))
    refused = {S.sharedUKReport, S.sharedUSReport, S.massReport, S.forceReport}
    kept = list(run('convert.rq'))
    check(len(kept) == 16 and {x.report for x in kept} == {x.report for x in hits} - refused,
          'missing, conflicting or old conventions, or ambiguous report value')
    print('QUDT | 20 conversions including two conventions on one result, four invalid cases withheld')

    g += read('bridge/salt.ttl', 'bridge/context.ttl')
    salt = list(run('salt-convert.rq'))
    answers = {str(x.report).split(':')[-1]: Fraction(str(x.converted)) for x in salt}
    check(len(salt) == 6 and answers == {k: Fraction(v) for k, v in
          dict(rate='0.00005844', elapsed='0.5', temp='293.15', repeatA='0.28',
               spacingA='0.28', spacingNm='2.8').items()}, 'salt conversions')
    dims = list(run('dimensions.rq'))
    check(len(dims) == len({d.dimension for d in dims}) == 7 and
          all(int(d.difference) == int(d.result) for d in dims), 'salt dimension vectors')
    values = list(run('derive.rq'))
    check(len(values) == 1 and Fraction(str(values[0].calculated)) ==
          Fraction(str(values[0].reported)) == Fraction(1, 1000), 'amount transfer rate')
    print('QUDT | six salt conversions, seven exponents, 0.001 mol/s')

    src = read('units/bridge-data.ttl')
    view = read('results/scoped/values.ttl', 'results/scoped/links.ttl')
    check(len(set(view.subjects(RDF.type, Q.QuantityValue))) == 20 and
          len(set(view.subjects(RDF.type, Q.Quantity))) == 18, 'quantity structure')
    check(len(src) == 98 and set(run('recover.rq', view).graph) == set(src), 'round trip')
    trace = next(view.subjects(RDF.type, P.Projection))
    report = view.value(trace, P.sourceReport, any=False)
    value = view.value(trace, P.projectedValue, any=False)
    view.set((value, Q.value, rdf.Literal('999999.9', datatype=XSD.decimal)))
    recovered = run('recover.rq', view).graph
    check(set(recovered.subjects(RDF.type, C.ont00002087)) ==
          set(src.subjects(RDF.type, C.ont00002087)) - {report}, 'altered report admitted')
    print('QUDT | 98 scoped statements recovered, altered value rejected')


if __name__ == '__main__':
    rdf.NORMALIZE_LITERALS = False
    bundle = Path(sys.argv[1])
    data = Graph()
    for file in (bundle/'external/QUDT').glob('*.ttl'):
        data.parse(data=file.read_bytes(), format='turtle')
    verify(bundle, data)
