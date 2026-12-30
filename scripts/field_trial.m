function field_trial(model, drive, mesh_level)
  % Run from an isolated working directory. See docs/six-layer-study/em-trial.md.
  prefix = '/opt/openems';
  addpath([prefix '/share/CSXCAD/matlab']);
  addpath([prefix '/share/openEMS/matlab']);
  assert(any(drive == 1:4) && any(mesh_level == 1:3));
  assert(any(strcmp(model,{'guide','control','trial','controlwide','trialwide',...
                           'trialthin','trialthick','trialloss','controlloss',...
                           'controllaunch','triallaunch','triallaunchwide'})));
  folder = sprintf('%s-m%d-p%d',model,mesh_level,drive);
  if exist(folder,'dir'), error('Use a fresh simulation folder'); end
  mkdir(folder);
  if strcmp(model,'guide')
    % Air-filled WR90 with analytic TE10 phase. Distinct from the PCB ports.
    F = InitFDTD('NrTS',15000,'EndCriteria',1e-7,'OverSampling',5);
    F = SetGaussExcite(F,10e9,2.5e9);
    F = SetBoundaryCond(F,{'PEC','PEC','PEC','PEC','PML_8','PML_8'});
    a = 22.86; b = 10.16;
    g.x = linspace(0,a,46); g.y = linspace(0,b,21); g.z = 0:0.5:100;
    C = DefineRectGrid(InitCSX(),1e-3,g);
    [C,p{1}] = AddRectWaveGuidePort(C,0,1,[0 0 10],[a b 15],'z',a*1e-3,b*1e-3,'TE10',1);
    [C,p{2}] = AddRectWaveGuidePort(C,0,2,[0 0 90],[a b 85],'z',a*1e-3,b*1e-3,'TE10');
    freq = [9 10 11]*1e9;
  else
    [C,F,p] = pcb(model,drive,mesh_level);
    freq = [978 1030 1090 2437]*1e6;
  end
  WriteOpenEMS([folder '/case.xml'],F,C);
  cmd = ['cd ' folder ' && ' prefix '/bin/openEMS case.xml --numThreads=4 >engine.log 2>&1'];
  if system(cmd) ~= 0, error(['Solver failed in ' folder]); end
  log = fileread([folder '/engine.log']);
  if isempty(regexp(log,'RunFDTD: end-criteria .* reached after','once'))
    error(['No energy convergence. Reject ' folder]);
  end
  p = calcPort(p,folder,freq);
  result = freq(:);
  for k = 1:length(p)
    s = p{k}.uf.ref ./ p{drive}.uf.inc;
    result = [result 20*log10(abs(s(:))) arg(s(:))*180/pi];
  end
  disp(result);
  assert(all(isfinite(result(:))));
  if ~endsWith(model,'loss')
    assert(max(abs(sum(10.^(result(:,2:2:end)/10),2)-1)) < 1e-3);
  end
  dlmwrite([folder '/response.csv'],result,'precision',12);
  if strcmp(model,'guide')
    beta = sqrt((2*pi*freq/299792458).^2 - (pi/(a*1e-3))^2);
    phase_error = angle(s .* exp(1i*beta*0.070))*180/pi;
    fprintf('Phase error, deg: '); disp(phase_error);
    assert(max(abs(phase_error)) < 2 && max(abs(result(:,4))) < 0.2);
    assert(max(result(:,2)) < -25);
  end
end

function [C,F,p] = pcb(model,drive,level)
  source = regexp(model,'^(control|trial)(launch)?','match','once');
  launch = endsWith(source,'launch');
  stack = dlmread([source '-stack.txt']);
  h = stack(1); er = stack(2); t = stack(3); tan_delta = stack(4); L = stack(5);
  if strcmp(model,'trialthin'), h = h*0.90; end
  if strcmp(model,'trialthick'), h = h*1.10; end
  ports = dlmread([source '-ports.txt']);
  shape = dlmread([source '-shapes.txt']);
  vias = dlmread([source '-vias.txt']);
  c = ports(:,1); w = ports(:,2);
  % Keep both copper edges and the port center on mesh nodes.
  n = [2 3 4](level);
  if launch
    pitch = [0.066 0.046 0.033](level);
    x = linspace(c(2)-w(2)/2,c(2)+w(2)/2,2*n+1);
    side = linspace(c(1)-w(1)/2,c(1)+w(1)/2,2*ceil(w(1)/2/pitch)+1);
    mid = linspace(x(end),side(1),ceil((side(1)-x(end))/pitch)+1);
    left = linspace(-1.7,x(1),ceil((x(1)+1.7)/pitch)+1);
    right = linspace(side(end),8.4,ceil((8.4-side(end))/pitch)+1);
    g.x = SmoothMeshLines([-3.9 left(1:end-1) x mid(2:end-1) side right(2:end) 10.6],0.26,1.4);
    g.y = SmoothMeshLines([-2.4 linspace(0,L,ceil(L/pitch)+1) L+2.4],0.30,1.4);
  else
    x = linspace(c(1)-w(1)/2,c(1)+w(1)/2,2*n+1);
    side = linspace(c(2)-w(2)/2,c(2)+w(2)/2,2*n+1);
    mid = linspace(x(end),side(1),[38 56 75](level)+1);
    outer = linspace(x(1)-0.30,x(1),ceil(0.30/(x(2)-x(1)))+1);
    g.x = SmoothMeshLines([-3.9 -1.6 outer(1:end-1) x mid(2:end-1) side 4.6],0.26,1.4);
    g.y = SmoothMeshLines([-2.4 linspace(0,L,[72 106 143](level)) L+2.4],0.30,1.4);
  end
  g.z = SmoothMeshLines([linspace(0,h,[5 6 7](level)) h+t 3.4],0.25,1.45);
  if endsWith(model,"wide")
    g.x = [g.x(1)+(-4:-1)*0.26 g.x g.x(end)+(1:4)*0.26];
    g.y = [g.y(1)+(-4:-1)*0.30 g.y g.y(end)+(1:4)*0.30];
    g.z = [g.z g.z(end)+(1:4)*0.25];
  end
  F = InitFDTD('NrTS',98000,'EndCriteria',1e-8,'OverSampling',6);
  if endsWith(model,'loss')
    F = SetGaussExcite(F,2e9,1.6e9);  % Keep DC out of the conducting dielectric.
  else
    F = SetGaussExcite(F,0,5.8e9);
  end
  F = SetBoundaryCond(F,{'PEC','PEC','PEC','PEC','PEC','PEC'});
  C = DefineRectGrid(InitCSX(),1e-3,g);
  C = AddMaterial(C,'board');
  % Convert the native loss tangent to constant conductivity *only* at 1090 MHz.
  kappa = 0;
  if endsWith(model,'loss'), kappa = tan_delta * 2*pi*1090e6 * 8.8541878128e-12 * er; end
  C = SetMaterialProperty(C,'board','Epsilon',er,'Kappa',kappa);
  C = AddBox(C,'board',1,[g.x(1) g.y(1) 0],[g.x(end) g.y(end) h]);
  C = AddMetal(C,'copper');
  C = AddMaterial(C,'slot');
  C = SetMaterialProperty(C,'slot','Epsilon',1);
  for k=1:max(shape(:,1))
    rows = shape(shape(:,1)==k,:);
    if rows(1,2)
      C = AddLinPoly(C,'slot',4,2,h,rows(:,3:4)',t);
    else
      C = AddLinPoly(C,'copper',3,2,h,rows(:,3:4)',t);
    end
  end
  for v=vias'
    C = AddCylinder(C,'copper',5,[v(1:2)' 0],[v(1:2)' h+t],v(3));
  end
  for k=1:(4-2*launch)
    if launch, i=k; else i=ceil(k/2); end
    y=L*mod(k-1,2);
    [C,p{k}] = AddLumpedPort(C,8,k,50,[c(i)-w(i)/2 y 0],[c(i)+w(i)/2 y h],[0 0 1],k==drive);
  end
end
