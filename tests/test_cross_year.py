"""Synthetic Brewster calendar boundary regression; no student data."""
from datetime import date, timedelta
from io import BytesIO
import unittest
from reportlab.pdfgen.canvas import Canvas
from calendar_parser import parse_pdf

HEADER = 'November, 2026 – January, 2027'
SAME_YEAR = 'November – December, 2026'
NAME = 'fictional-202611-202701.pdf'
WEEK = ('Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday')

def fixture(heading=HEADER, end=date(2027, 1, 2), location='Lee County',
            empty=False, january_label='January 1, 27', broken_day=False,
            second_heading=None, second_site=None, pages_sites=None,
            pages=None, grid_label=None, grid_gap=None):
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(850, 650))
    plan = pages or [(site, heading, date(2026, 11, 29), end) for site in pages_sites or [location]]
    for page_site, page_heading, page_start, page_end in plan:
        canvas.setFont('Helvetica', 9)
        canvas.drawString(20, 630, 'Ricky Rescue - Brewster Ambulance Service ' + page_site)
        canvas.drawString(20, 615, page_heading)
        if second_heading:
            canvas.drawString(20, 606, second_heading)
        if second_site:
            canvas.drawString(20, 605, 'Ricky Rescue - Brewster Ambulance Service ' + second_site)
        if grid_label:
            canvas.drawString(20, 598, grid_label)
        for col, label in enumerate(WEEK):
            canvas.drawCentredString(75+col*110, 590, label)
        if grid_gap:
            canvas.drawString(20, 579, grid_gap)
        d = page_start
        while d <= page_end:
            col, week = (d.weekday()+1)%7, (d-page_start).days//7
            x, y = 44+col*110, 569-week*78
            label = d.strftime('%B ') + str(d.day) if d.day == 1 or d == page_start else str(d.day)
            if d == date(2027,1,1):
                label = january_label
            if broken_day and d == date(2026,12,12):
                label = '13'
            canvas.setFillColorRGB(0,0,0)
            canvas.drawString(x, y, label)
            people = {date(2026,12,9): 'Fictional Oak', date(2026,12,13): 'Fictional Ash',
                      date(2027,1,1): 'Fictional Pine'}
            if not empty and d in people:
                canvas.setFillColorRGB(.6,.85,1)
                canvas.rect(x-2,y-50,95,35,fill=1,stroke=0)
                canvas.setFillColorRGB(0,0,0)
                canvas.drawString(x,y-24,'08:00 - 20:00')
                canvas.drawString(x,y-37,'Student: '+people[d]+' (EMT)')
            d += timedelta(days=1)
        canvas.drawString(20, 55, 'Calendar generated on 12/5/2026 at 1:00 AM')
        canvas.showPage()
    canvas.save()
    return stream.getvalue()

class CrossYearTest(unittest.TestCase):
    def test_sparse_cross_year(self):
        result = parse_pdf(fixture(),NAME)
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual(result['coverage'][0]['start'], '2026-11-29')
        self.assertEqual(result['coverage'][0]['end'], '2027-01-02')
        self.assertEqual([x['date'] for x in result['shifts']],
                         ['2026-12-09','2026-12-13','2027-01-01'])
        self.assertEqual([x['start_at'] for x in result['shifts']],
                         ['2026-12-09T08:00:00-05:00','2026-12-13T08:00:00-05:00','2027-01-01T08:00:00-05:00'])

    def test_empty_collier_is_complete_only_with_real_grid(self):
        result = parse_pdf(fixture(location='Collier',empty=True),NAME)
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual(result['shifts'], [])
        self.assertEqual(result['coverage'][0]['location'], 'Brewster Ambulance Service Collier')

    def test_vendor_month_grid_label_is_not_a_second_reporting_window(self):
        for site, empty in [('Lee County', False), ('Collier', True)]:
            with self.subTest(site=site):
                r = parse_pdf(fixture(location=site, empty=empty, grid_label='Month'), NAME)
                self.assertTrue(r['coverage_complete'], r['errors'])
                self.assertEqual((r['coverage'][0]['start'], r['coverage'][0]['end']),
                                 ('2026-11-29', '2027-01-02'))
                self.assertEqual([s['date'] for s in r['shifts']],
                                 [] if empty else ['2026-12-09','2026-12-13','2027-01-01'])

    def test_vendor_month_label_never_masks_an_additional_date_claim(self):
        for args in [
            dict(grid_label='Month: February 2027'),
            dict(grid_label='Month February, 2027'),
            dict(grid_label='Month', second_heading='Month'),
            dict(grid_label='Month', second_heading='Schedule: Feb 2027 – Mar 2027'),
            dict(grid_label='Month', second_heading='Report period (Feb 2027 – Mar 2027): '+HEADER),
        ]:
            with self.subTest(args=args):
                r = parse_pdf(fixture(empty=True, **args), NAME)
                self.assertFalse(r['coverage_complete'])
                self.assertEqual(r['errors'][0]['category'], 'INVALID_DATE')
                self.assertEqual((r['coverage'], r['shifts']), ([], []))

    def test_no_coverage_from_unexplained_pre_date_row_text(self):
        cases = [
            ('Report period: February, 2027 – March, 2027', 'INVALID_DATE'),
            ('Month', 'INVALID_DATE'),
            ('02/2027 – 03/2027', 'INVALID_DATE'),
            ('Calendar generated on 12/5/2026 at 1:00 AM', 'INVALID_DATE'),
            ('Calendar generated on 12/9/2026 at 1:00 AM', 'SOURCE_VERSION'),
        ]
        for gap, category in cases:
            for label in [None, 'Month']:
                with self.subTest(gap=gap, label=label):
                    r = parse_pdf(fixture(empty=True, grid_label=label, grid_gap=gap), NAME)
                    self.assertFalse(r['coverage_complete'])
                    self.assertEqual(r['errors'][0]['category'], category)
                    self.assertEqual((r['coverage'], r['shifts']), ([], []))

    def test_same_year_still_complete(self):
        result = parse_pdf(fixture(heading=SAME_YEAR,end=date(2026,12,26)), 'fictional-202611-202612.pdf')
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual([x['date'] for x in result['shifts']], ['2026-12-09','2026-12-13'])

    def test_exclusive_filename_window_still_works(self):
        result = parse_pdf(fixture(), 'fictional-202611-202702.pdf')
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual(result['coverage'][0]['filename_end_semantics'], 'exclusive_month')

    def test_reject_ambiguous_heading_invalid_year_and_mismatched_filename(self):
        for heading, name in [
            ('November, 2026 – January, 2028',NAME),
            ('November, 2026 – January, 2026',NAME),
            ('November, 2026 – January, 2027 / 2028',NAME),
            ('November, 2026 January, 2027',NAME),
            (HEADER,'fictional-202611-202612.pdf'),
        ]:
            with self.subTest(heading=heading,name=name):
                r = parse_pdf(fixture(heading=heading),name)
                self.assertFalse(r['coverage_complete'])
                self.assertEqual(r['shifts'],[])
                self.assertEqual(r['errors'][0]['category'],'INVALID_DATE')

    def test_reject_wrong_only_apparent_cell_year_and_broken_sequence(self):
        for kwargs in [{'january_label':'January 1, 26'},{'broken_day':True}]:
            with self.subTest(kwargs=kwargs):
                r = parse_pdf(fixture(**kwargs),NAME)
                self.assertFalse(r['coverage_complete'])
                self.assertEqual(r['shifts'],[])
                self.assertEqual(r['errors'][0]['category'],'INVALID_DATE')

    def test_untrusted_empty_reports_cannot_claim_authoritative_coverage(self):
        cases = [
            ({'heading': 'November, 2026 – January, 2026 (draft)'}, 'INVALID_DATE'),
            ({'heading': 'November, 2026', 'second_heading': 'Archive label: January'}, 'INVALID_DATE'),
            ({'second_site': 'Collier'}, 'UNKNOWN_LOCATION'),
            ({'second_heading': 'January, 2027 (draft)'}, 'INVALID_DATE'),
            ({'second_heading': 'January, 2027'}, 'INVALID_DATE'),
            ({'second_heading': 'Report period: February, 2027 – March, 2027'}, 'INVALID_DATE'),
            ({'second_heading': 'Calendar date range: 2027-02-01 to 2027-03-31'}, 'INVALID_DATE'),
            ({'second_heading': 'Printed schedule says February, 2027 to March, 2027'}, 'INVALID_DATE'),
            ({'second_heading': 'Period: unknown'}, 'INVALID_DATE'),
            ({'second_heading': 'Schedule: Feb 2027 – Mar 2027'}, 'INVALID_DATE'),
            ({'second_heading': 'Report period (MM/YYYY): 02/2027 – 03/2027'}, 'INVALID_DATE'),
            ({'second_heading': 'Extra label: Feb. 2027 – Mar. 2027'}, 'INVALID_DATE'),
            ({'second_heading': 'Extra label: 02/2027 – 03/2027'}, 'INVALID_DATE'),
            ({'second_heading': 'Coverage window (YYYY-MM): 2027-02 – 2027-03'}, 'INVALID_DATE'),
            ({'second_heading': 'Schedule (M/YY): 02/27 – 03/27'}, 'INVALID_DATE'),
            ({'second_heading': 'Alternate period — Q1 / 27'}, 'INVALID_DATE'),
            ({'second_heading': 'Archive label: January 2028'}, 'INVALID_DATE'),
            ({'second_heading': f'Report period (Feb 2027 – Mar 2027): {HEADER}'}, 'INVALID_DATE'),
            ({'second_heading': f'Report period (MM/YYYY) (future window): {HEADER}'}, 'INVALID_DATE'),
            ({'second_heading': f'Report period (unrecognized): {HEADER}'}, 'INVALID_DATE'),



        ]
        for kwargs, category in cases:
            with self.subTest(kwargs=kwargs):
                # Even without filename corroboration, the labels and grid
                # may not turn an ambiguous empty report into cancellations.
                result = parse_pdf(fixture(empty=True, **kwargs))
                self.assertFalse(result['coverage_complete'])
                self.assertEqual(result['coverage'], [])
                self.assertEqual(result['shifts'], [])
                self.assertEqual(result['errors'][0]['category'], category)

    def test_duplicate_same_site_is_not_conflicting(self):
        result = parse_pdf(fixture(empty=True, second_site='Lee County'), NAME)
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual(result['shifts'], [])

    def test_pages_cannot_claim_coverage_for_distinct_sites(self):
        result = parse_pdf(fixture(empty=True, pages_sites=['Lee County','Collier']), NAME)
        self.assertFalse(result['coverage_complete'])
        self.assertEqual(result['page_count'], 2)
        self.assertEqual(result['errors'][-1]['category'], 'UNKNOWN_LOCATION')

    def test_agreeing_period_label_and_unrelated_metadata_do_not_expand_coverage(self):
        for note in (f'Report period: {HEADER}', f'Report period (MM/YYYY): {HEADER}',
                     'Archive label: January'):
            with self.subTest(note=note):
                result = parse_pdf(fixture(second_heading=note), NAME)
                self.assertTrue(result['coverage_complete'], result['errors'])
                self.assertEqual(result['coverage'][0]['end'], '2027-01-02')

    def test_one_document_must_have_one_printed_month_window(self):
        for windows in [(HEADER, SAME_YEAR), (SAME_YEAR, HEADER)]:
            with self.subTest(windows=windows):
                docs=[('Lee County', h, date(2026, 11, 29), date(2026, 12, 5)) for h in windows]
                # Neither the name, the matched site nor locally valid dates resolve
                # conflicting printed authority across two pages.
                result=parse_pdf(fixture(empty=True, pages=docs))
                self.assertFalse(result['coverage_complete'])
                self.assertEqual(result['page_count'], 2)
                self.assertEqual(result['errors'][-1]['reason'], 'Pages disagree on printed month window')
                self.assertIn(result['errors'][-1], result['unresolved_blocks'])

    def test_same_explicit_window_may_span_multiple_disjoint_pages(self):
        docs=[('Lee County', HEADER, date(2026, 11, 29), date(2026, 12, 26)),
              ('Lee County', HEADER, date(2026, 12, 27), date(2027, 1, 2))]
        result=parse_pdf(fixture(pages=docs), NAME)
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual([p['printed_month_window'] for p in result['coverage']], [['2026-11','2027-01']]*2)
        self.assertEqual([s['date'] for s in result['shifts']], ['2026-12-09','2026-12-13','2027-01-01'])

    def test_december_january_heading_handles_rollover(self):
        result=parse_pdf(fixture(heading='December, 2026 – January, 2027',
            pages=[('Lee County', 'December, 2026 – January, 2027', date(2026,12,27), date(2027,1,2))]),
            'fictional-202612-202701.pdf')
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual(result['shifts'][0]['date'],'2027-01-01')

    def test_competing_publication_stamps_hold_without_coverage(self):
        for new in ('Calendar generated on 12/9/2026 at 1:00 AM',
                    'Calendar generated on 12/3/2026 at 1:00 AM',
                    'Calendar generated on unavailable'):
            with self.subTest(new=new):
                result=parse_pdf(fixture(empty=True, second_heading=new), NAME)
                self.assertFalse(result['coverage_complete'])
                self.assertEqual(result['coverage'], [])
                self.assertEqual(result['errors'][0]['category'], 'SOURCE_VERSION')

    def test_equal_publication_repeat_is_not_conflicting(self):
        result=parse_pdf(fixture(second_heading='Calendar generated on 12/5/2026 at 1:00 AM'), NAME)
        self.assertTrue(result['coverage_complete'], result['errors'])
        self.assertEqual(result['generated_at'],'2026-12-05T01:00:00-05:00')
