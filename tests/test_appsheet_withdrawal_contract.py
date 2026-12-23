"""Guard the saved AppSheet rules against blanket review gates and early clearance."""
import json
from pathlib import Path
import unittest

RULES=json.loads((Path(__file__).parents[1]/'appsheet'/'withdrawal_rules.json').read_text())['changes']

class WithdrawalContractTests(unittest.TestCase):
    def test_active_hold_precedes_any_recorded_or_clear_outcome(self):
        for table,column in [('Medical Treatments','MedicalStatus'),('Medical Treatments','Withdrawal display'),('Ranch Tracker LIN','Withdrawal')]:
            formula=RULES[table][column]['formula']
            hold=formula.index('[MeatHoldUntil] > NOW()') if table=='Medical Treatments' else formula.index('Medical Treatments[MeatHoldUntil]')
            # The animal formula first checks an active hold via SELECT; the
            # final Clear fallback must remain after the actual hold dates.
            self.assertNotIn('"Clear"',formula[:hold])
            if column=='MedicalStatus':
                self.assertLess(formula.index('"Withdrawal hold active"'),formula.index('ISNOTBLANK([MeatHoldUntil])'))
    def test_optional_details_do_not_gate_withdrawal_math_or_status(self):
        for table,column in [('Medical Treatments','MeatHoldUntil'),('Medical Treatments','MedicalStatus'),('Medical Treatments','Withdrawal display'),('Ranch Tracker LIN','Withdrawal')]:
            formula=RULES[table][column]['formula']
            for optional in ['[LotNumber]','[Veterinarian]','[InstructionsSource]','"Needs review"','"Label use confirmed"']:
                self.assertNotIn(optional,formula)
    def test_current_forms_accept_missing_optional_details(self):
        columns=RULES['Medical Treatments']
        for name in ['Amount','Unit','Route','AdministeredBy','InstructionsSource','Veterinarian','VetInstructions','VetMeatHoldUntil','MeatHoldUntil','WithdrawalStatus']:
            self.assertEqual(columns[name]['required'],'FALSE')
        self.assertEqual(columns['WithdrawalBasis']['initial'],'""')
        self.assertEqual(RULES['Group Treatments']['Withdrawal status']['initial'],'""')
    def test_presets_require_an_exact_product_route_and_species(self):
        formula=RULES['Medical Treatments']['MeatHoldUntil']['formula']
        for condition in ['[Product] = [MedicationLabel].[ProductName]','[Route] = [MedicationLabel].[Route]','[Animal].[Species] = [MedicationLabel].[Species]','[MedicationLabel].[Active] = "Y"','[LabelMeatDays] >= 0']:
            self.assertIn(condition,formula)
    def test_voids_and_corrections_remain_excluded_from_animal_clearance(self):
        formula=RULES['Ranch Tracker LIN']['Withdrawal']['formula']
        self.assertIn('"Voided", "Superseded by correction"',formula)
        self.assertIn('"No treatments recorded"',formula)
        self.assertIn('Medical Treatments[MedicalStatus]',formula)

if __name__=='__main__':unittest.main()
