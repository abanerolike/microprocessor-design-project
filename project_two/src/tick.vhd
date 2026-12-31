LIBRARY ieee;
USE ieee.std_logic_1164.ALL;

-- One model step is 50 clocks of CLOCK_50 (1 us). c is the clock inside the step, so the step
-- schedule can start each operation at a fixed clock. The states are written at the edge that ends c = 49.
-- The grid model updates once every 1024 steps, in the step with k mod 1024 = 1023. Only its UFLS
-- registers are written earlier in that step, at c = 12 to 18. load sets the start position for a test.
-- go = 0 holds the step at c = 45. The averaged model writes no register at that clock (its last work
-- register is written at c = 42). The PWM writes there and counts every clock, so it runs with en = NOT hl;
-- hl marks the repeated clocks of c = 45. The model then stops inside a step and goes on bit for bit the
-- same after go returns: pause, single steps and slow motion all use this.
ENTITY tick IS
	PORT (clk, load : IN STD_LOGIC;
		k0   : IN INTEGER RANGE 0 TO 1023;
		c    : BUFFER INTEGER RANGE 0 TO 49;
		step : BUFFER STD_LOGIC;
		slow : OUT STD_LOGIC;
		go   : IN STD_LOGIC := '1';
		hl   : BUFFER STD_LOGIC := '0');
END tick;

ARCHITECTURE a OF tick IS
	SIGNAL cnt : INTEGER RANGE 0 TO 49;
	SIGNAL k   : INTEGER RANGE 0 TO 1023;
BEGIN
	PROCESS (clk)
	BEGIN
		IF clk = '1' AND clk'EVENT THEN
			hl <= '0';
			IF load = '1' THEN
				cnt <= 0;
				k <= k0;
			ELSIF cnt = 45 AND go = '0' THEN
				hl <= '1';
			ELSIF cnt = 49 THEN
				cnt <= 0;
				IF k = 1023 THEN
					k <= 0;
				ELSE
					k <= k + 1;
				END IF;
			ELSE
				cnt <= cnt + 1;
			END IF;
		END IF;
	END PROCESS;

	c <= cnt;
	step <= '1' WHEN cnt = 49 ELSE '0';
	slow <= '1' WHEN k = 1023 ELSE '0';
END a;
