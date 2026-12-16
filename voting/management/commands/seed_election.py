from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from django.conf import settings
from django.core.files import File

from accounts.models import EmailOTP, Voter
from core.models import Candidate, Constituency, ElectionConfig, Party, SeatType
from core.party_data import PARTY_CATALOG
from dashboard.integrity_chain import append_integrity_block
from dashboard.models import AuditLog, IntegrityBlock
from voting.models import Vote, VoteReceipt


class Command(BaseCommand):
    help = 'Seed demonstration data for the MNA & MPA Online Voting System.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Delete existing election data before seeding fresh demo records.',
        )
        parser.add_argument(
            '--closed',
            action='store_true',
            help='Seed the election schedule in a closed state (already ended) for results testing.',
        )
        parser.add_argument(
            '--live',
            action='store_true',
            help='Seed all 60 voters as unvoted with an upcoming schedule so Admin can dispatch passwords before voting starts.',
        )

    def handle(self, *args, **options):
        reset = options['reset']
        closed = options['closed']
        live = options['live']

        if not reset and (
            Constituency.objects.exists() or Voter.objects.exists() or Party.objects.exists()
        ):
            raise CommandError(
                'Database already contains election data. Re-run with --reset to wipe and reseed.'
            )

        with transaction.atomic():
            if reset:
                self._reset_data()

            admin_user = self._create_admin()
            constituencies = self._create_constituencies()
            parties = self._create_parties()
            candidates_by_code = self._create_candidates(constituencies, parties)
            voters = self._create_voters(constituencies)
            if not live:
                self._cast_seed_votes(voters, candidates_by_code)
            config = self._create_election_config(closed=closed, live=live)
            append_integrity_block(
                'election_genesis',
                {
                    'title': config.title,
                    'start': config.start_time.isoformat(),
                    'end': config.end_time.isoformat(),
                },
            )

        self.stdout.write(self.style.SUCCESS('Election demonstration data seeded successfully!'))
        self.stdout.write('')
        self.stdout.write('--- Demo Credentials ---')
        self.stdout.write(f'  Admin CNIC : {admin_user.cnic}   | Password: Admin@12345')
        self.stdout.write('  Voter Emails: bcsf24m001@pucit.edu.pk .. bcsf24m060@pucit.edu.pk')
        self.stdout.write('  Voter Password (initial seed, all 60 voters): Vote@12345')
        if live:
            self.stdout.write('  Mode: LIVE (all 60 voters unvoted, election upcoming — dispatch passwords then open voting)')
        else:
            self.stdout.write('  Unvoted Test Voters (51-60):')
            for voter in voters[50:]:
                self.stdout.write(
                    f'    {voter.cnic} | {voter.email} ({voter.full_name}) — '
                    f'{voter.mna_constituency.code} / {voter.mpa_constituency.code}'
                )
        self.stdout.write('')
        status_label = 'CLOSED' if closed else ('UPCOMING' if live else 'OPEN')
        self.stdout.write(
            f'  Election Window: {config.start_time:%Y-%m-%d %H:%M} to {config.end_time:%Y-%m-%d %H:%M} '
            f'({status_label})'
        )
        if not live:
            self.stdout.write('  Intentional 1st-place tie seeded in NA-114 (7 vs 7 votes).')

    def _reset_data(self):
        Vote.objects.all().delete()
        VoteReceipt.objects.all().delete()
        EmailOTP.objects.all().delete()
        AuditLog.objects.all().delete()
        IntegrityBlock.objects.all().delete()
        Candidate.objects.all().delete()
        Voter.objects.all().delete()
        Party.objects.all().delete()
        Constituency.objects.all().delete()
        ElectionConfig.objects.all().delete()

    def _create_admin(self):
        return Voter.objects.create_superuser(
            cnic='00000-0000000-1',
            email='admin@election.local',
            full_name='Chief Election Commissioner',
            password='Admin@12345',
        )

    def _create_constituencies(self):
        specs = [
            ('NA-114', 'Lahore-I', 'Lahore', SeatType.MNA),
            ('NA-115', 'Lahore-II', 'Lahore', SeatType.MNA),
            ('NA-116', 'Lahore-III', 'Lahore', SeatType.MNA),
            ('PP-140', 'Lahore-IV', 'Lahore', SeatType.MPA),
            ('PP-141', 'Lahore-V', 'Lahore', SeatType.MPA),
            ('PP-142', 'Lahore-VI', 'Lahore', SeatType.MPA),
        ]
        result = {}
        for code, name, city, seat_type in specs:
            result[code] = Constituency.objects.create(
                code=code, name=name, city=city, seat_type=seat_type
            )
        return result

    def _create_parties(self):
        """Create registered parties from core/party_catalog.json (same list as the home page)."""
        result = {}
        symbol_dir = settings.BASE_DIR / 'static' / 'images' / 'parties'
        for entry in PARTY_CATALOG:
            party = Party.objects.create(name=entry['name'], abbreviation=entry['abbr'])
            file_key = entry.get('fileKey') or entry.get('id', '')
            symbol_path = symbol_dir / f'{file_key}.png'
            if symbol_path.exists():
                with symbol_path.open('rb') as symbol_file:
                    party.symbol_image.save(f'{file_key}.png', File(symbol_file), save=True)
            result[entry['abbr']] = party
        return result

    def _create_candidates(self, constituencies, parties):
        # Lahore demonstration constituencies — real party labels from the shared catalog.
        roster = {
            'NA-114': [
                ('Khawaja Saad Rafique', 'PML-N'),
                ('Hamza Shehbaz', 'PPP'),
                ('Yasmin Rashid', 'PTI'),
                ('Arslan Cheema', None),
            ],
            'NA-115': [
                ('Maryam Nawaz', 'PML-N'),
                ('Salman Akram Raja', 'PTI'),
                ('Liaqat Baloch', 'JI'),
                ('Usman Khalid', None),
            ],
            'NA-116': [
                ('Shehbaz Sharif', 'PML-N'),
                ('Raja Pervaiz Ashraf', 'PPP'),
                ('Barrister Gohar Ali Khan', 'PTI'),
                ('Noman Ashraf', None),
            ],
            'PP-140': [
                ('Hamza Shehbaz', 'PML-N'),
                ('Saeed Ghani', 'PPP'),
                ('Hafiz Saad Hussain Rizvi', 'TLP'),
                ('Farhan Butt', None),
            ],
            'PP-141': [
                ('Maryam Nawaz', 'PML-N'),
                ('Murad Ali Shah', 'PPP'),
                ('Hafiz Naeem ur Rehman', 'JI'),
                ('Kiran Shahzad', None),
            ],
            'PP-142': [
                ('Arslan Cheema', None),
                ('Allama Shabbir Hassan Maisami', 'ITP'),
                ('Peer Zaheerul Hassan Shah', 'TLP'),
                ('Danish Iqbal', 'PML-N'),
            ],
        }
        candidates_by_code = {}
        for code, entries in roster.items():
            constituency = constituencies[code]
            created = []
            for full_name, party_abbr in entries:
                created.append(
                    Candidate.objects.create(
                        full_name=full_name,
                        party=parties[party_abbr] if party_abbr else None,
                        constituency=constituency,
                    )
                )
            candidates_by_code[code] = created
        return candidates_by_code

    STUDENT_NAMES_BY_ROLL = {
        1: 'Muhammad Huzaifa Farrukh',
        2: 'Hafiz M Talal',
        3: 'Hammad Ashfaq',
        5: 'Mirza Shahbaz Ali Baig',
        6: 'Asadullah',
        7: 'Maaz Bin Asif',
        9: 'Abdul Rahman Iqbal',
        10: 'Ali Hamza Maqsood',
        11: 'Muhammad Saad',
        12: 'Anus Toqeer',
        13: 'Zainab Irfan',
        14: 'Muhammad Soman Shabbir Abbasi',
        15: 'Muhammad Ahmad',
        16: 'Farah Tanveer',
        17: 'Umer Farooq Afridi',
        18: 'Muhammad Sultan',
        19: 'Abdul Rehman Gulshan',
        21: 'Abdul Rahman Bin Abid',
        22: 'Muhammad Waleed Bin Imran',
        24: 'Rabia',
        27: 'Maham Waseem',
        28: 'Sana Saqib',
        29: 'Hassan Askari',
        30: 'Muhammad Dawood',
        31: 'Emaan Fatima',
        32: 'Ayesha Bint E Younas',
        33: 'Syed Ahmad Raza',
        34: 'Muhammad Abdullah Bajwa',
        35: 'Ali Hamza Abdul Razzaq',
        37: 'Faizan Asif',
        38: 'Hifza Malook',
        39: 'Ali Hamza Bhatti',
        41: 'Ahmad Fayyaz',
        42: 'Saad Mujib',
        43: 'Muhammad Ahsan Imran',
        44: 'Maila Chaudhry',
        45: 'Hareem Fatima',
        46: 'Gulshan Mushtaq',
        49: 'Huzayfa Siddique',
        50: 'Maryam Raza',
        51: 'Hafza Kokab',
        52: 'Rida Amir',
        53: 'Junaid Javed',
        55: 'Ahmed Tanveer',
        60: 'Ayesha Hassan',
    }

    def _create_voters(self, constituencies):
        first_names = [
            'Ali', 'Sara', 'Ahmed', 'Fatima', 'Hassan',
            'Zara', 'Umar', 'Ayesha', 'Bilal', 'Hira',
            'Hamza', 'Maryam', 'Usman', 'Noor', 'Saad',
        ]
        last_names = ['Khan', 'Malik', 'Sheikh', 'Raza', 'Butt', 'Chaudhry']

        # 50 pre-voted voters: 17 in (NA-114, PP-140), 17 in (NA-115, PP-141), 16 in (NA-116, PP-142)
        # + 10 unvoted test voters spread across all constituencies.
        pairings = (
            [('NA-114', 'PP-140')] * 17
            + [('NA-115', 'PP-141')] * 17
            + [('NA-116', 'PP-142')] * 16
            + [
                ('NA-114', 'PP-140'),
                ('NA-114', 'PP-141'),
                ('NA-115', 'PP-141'),
                ('NA-115', 'PP-142'),
                ('NA-116', 'PP-142'),
                ('NA-116', 'PP-140'),
                ('NA-114', 'PP-140'),
                ('NA-115', 'PP-141'),
                ('NA-116', 'PP-142'),
                ('NA-114', 'PP-142'),
            ]
        )

        voters = []
        for idx, (mna_code, mpa_code) in enumerate(pairings, start=1):
            cnic = f'35201-{1000000 + idx}-1'
            email = f'bcsf24m{idx:03d}@pucit.edu.pk'
            default_name = f'{first_names[(idx - 1) % len(first_names)]} {last_names[(idx - 1) % len(last_names)]} {idx}'
            full_name = self.STUDENT_NAMES_BY_ROLL.get(idx, default_name)
            voter = Voter.objects.create_user(
                cnic=cnic,
                email=email,
                full_name=full_name,
                password='Vote@12345',
                mna_constituency=constituencies[mna_code],
                mpa_constituency=constituencies[mpa_code],
                must_change_password=False,
            )
            voters.append(voter)
        return voters

    def _cast_seed_votes(self, voters, candidates_by_code):
        now = timezone.now()

        # Vote distributions match exact pre-voted counts per constituency (17, 17, 16)
        distributions = {
            'NA-114': [0] * 7 + [1] * 7 + [2] * 2 + [3] * 1,  # Intentional 7-7 tie for 1st!
            'NA-115': [0] * 8 + [1] * 5 + [2] * 3 + [3] * 1,
            'NA-116': [0] * 7 + [1] * 5 + [2] * 3 + [3] * 1,
            'PP-140': [0] * 8 + [1] * 5 + [2] * 3 + [3] * 1,
            'PP-141': [0] * 7 + [1] * 5 + [2] * 4 + [3] * 1,
            'PP-142': [0] * 6 + [1] * 5 + [2] * 3 + [3] * 2,  # Independent wins PP-142!
        }

        offsets = {code: 0 for code in distributions}
        votes_to_create = []
        receipts_to_create = []

        for idx, voter in enumerate(voters[:50], start=1):
            mna_code = voter.mna_constituency.code
            mpa_code = voter.mpa_constituency.code

            mna_cand_idx = distributions[mna_code][offsets[mna_code]]
            offsets[mna_code] += 1
            mpa_cand_idx = distributions[mpa_code][offsets[mpa_code]]
            offsets[mpa_code] += 1

            mna_candidate = candidates_by_code[mna_code][mna_cand_idx]
            mpa_candidate = candidates_by_code[mpa_code][mpa_cand_idx]

            votes_to_create.append(
                Vote(
                    candidate=mna_candidate,
                    constituency=voter.mna_constituency,
                    seat_type=SeatType.MNA,
                )
            )
            votes_to_create.append(
                Vote(
                    candidate=mpa_candidate,
                    constituency=voter.mpa_constituency,
                    seat_type=SeatType.MPA,
                )
            )
            receipts_to_create.append(
                VoteReceipt(
                    receipt_code=f'VOTE-SEED-{idx:04d}',
                    mna_constituency=voter.mna_constituency,
                    mpa_constituency=voter.mpa_constituency,
                )
            )

            Voter.objects.filter(pk=voter.pk).update(
                has_voted_mna=True,
                has_voted_mpa=True,
                voted_at=now - timedelta(minutes=60 - idx),
            )
            append_integrity_block(
                'anonymous_ballot',
                {
                    'receipt_code': f'VOTE-SEED-{idx:04d}',
                    'mna': {'constituency': mna_code, 'candidate_id': mna_candidate.pk},
                    'mpa': {'constituency': mpa_code, 'candidate_id': mpa_candidate.pk},
                    'seed': True,
                },
            )

        Vote.objects.bulk_create(votes_to_create)
        VoteReceipt.objects.bulk_create(receipts_to_create)

    def _create_election_config(self, closed=False, live=False):
        now = timezone.now()
        if closed:
            start_time = now - timedelta(hours=9)
            end_time = now - timedelta(hours=1)
        elif live:
            start_time = now + timedelta(minutes=10)
            end_time = now + timedelta(hours=2)
        else:
            start_time = now - timedelta(hours=1)
            end_time = now + timedelta(hours=8)

        return ElectionConfig.objects.create(
            title='General Elections 2026 (MNA & MPA)',
            start_time=start_time,
            end_time=end_time,
            is_active=True,
        )
