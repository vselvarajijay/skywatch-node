function field_trial_review(check_saved)
  if nargin==0 || ~check_saved, run_all(); end
  % Test numerical repeatability of the specific quantities reported at 1090 MHz.
  pair = at1090('trial',2,1);
  reverse = at1090('trial',2,3);
  fine = at1090('trial',3,1);
  assert(abs(pair(6) - reverse(2)) < 0.1 && abs(pair(6) - fine(6)) < 0.5);
  launch = at1090('triallaunch',2,1);
  reverse = at1090('triallaunch',2,2);
  fine = at1090('triallaunch',3,1);
  assert(abs(launch(4) - reverse(2)) < 0.05 && abs(launch(2) - fine(2)) < 0.5);
  fprintf('Numerical checks passed. RF acceptance still requires hardware.\n');
end

function run_all()
  % Fail fast on the known guide before running any board model.
  field_trial('guide',1,1);
  for level=1:3
    field_trial('control',1,level);
    field_trial('trial',1,level);
  end
  for model={'controlwide','trialwide','trialthin','trialthick','controlloss','trialloss'}
    field_trial(model{1},1,2);
  end
  field_trial('trial',3,2);
  for level=1:2
    field_trial('controllaunch',1,level);
    field_trial('triallaunch',1,level);
  end
  field_trial('triallaunch',1,3);
  field_trial('triallaunchwide',1,2);
  field_trial('triallaunch',2,2);

end

function row = at1090(model,level,drive)
  path = sprintf('%s-m%d-p%d/response.csv',model,level,drive);
  data = dlmread(path,',');
  row = data(data(:,1)==1090e6,:);
  assert(rows(row)==1);
end
